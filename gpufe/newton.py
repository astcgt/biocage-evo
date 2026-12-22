"""GPU implicit solver: (modified) Newton with the exact element tangent and a cuDSS sparse direct solve.

Why not pure dynamic relaxation: with bone (12 GPa) and nucleus (1 MPa, nu 0.49) in one model the explicit iteration
needs > 10^4 iterations per load increment (gate 2 diagnostic, 2026-10-26). Here each increment is a few Newton steps.
Friction keeps the explicit treatment of solver.py (stick trial from the increment-start anchor, Coulomb return to the
slip cone, exactly as FESlidingElasticInterface::ContactTraction); the tangent used for the solve is a fixed,
slightly stiffer approximation (contact penalty k I on touching nodes), so a stick / slip switch never makes the
linear system jump (initial-stiffness idea, Zienkiewicz) and the iteration stays a contraction; backtracking on the
residual norm guards the large steps.

Unknowns: free node dofs + free rigid-body dofs (translation of the COM, small rotation about it); a prolongation
matrix P maps them to all node dofs (rigid nodes: dx = dc + dtheta x (x - c)), K_red = P^T K P.
Element tangents come from forward-mode autodiff of the same stress functions verified in gate 1 (kern.P_*).
"""
import time as _time, numpy as np, torch, cupy as cp, cupyx.scipy.sparse as csp
import os as _os, glob as _glob
from nvmath.sparse.advanced import DirectSolver, DirectSolverOptions, DirectSolverMatrixType as _MT, DirectSolverMatrixViewType as _VT
import kern, contact, solver as S
from solver import TRA, ROT, rotvec_to_R
from mech import DT


def _to_cp(t): return cp.from_dlpack(t.contiguous())


def _mt_lib():
    """cuDSS threading layer (reordering on the host is single-threaded without it); None if not installed."""
    try:
        import nvidia
        for p in list(nvidia.__path__):
            for f in _glob.glob(_os.path.join(p, '*', 'lib', 'libcudss_mtlayer_gomp.so*')): return f
    except Exception: pass
    return None


def _to_t(a): return torch.from_dlpack(a)


class CycleWatch:
    """Detection of a period-2 cycle of the Newton iterates (option cycle_accept of NewtonSolver, mm; None: off).
    A contact node that changes state in every iteration (stick / slip, or the master facet) makes the iterates alternate between
    two states: the residual and the step stay the same and the ratio tests of the stop rule are never met.
    push(x, a) takes the iterate after a step and the line-search factor a of that step and returns (accept, pattern, amplitude):
      amplitude  largest node move between the last two iterates (mm)
      pattern    the iterate is back at the one of two steps ago (within 5 % of the amplitude), the step was not a strongly cut
                 line step (a >= ls_conv_min) and the amplitude is not zero: seen in two steps in a row
      accept     pattern, and both amplitudes are at most `limit`
    Inferred, not proved: at acceptance the state lies between the two alternating states, so its distance from a solution
    of the node that switches is of the order of the amplitude (measured against a run that converged by the ratio tests:
    verification plan item V6)."""
    def __init__(self, limit, ls_conv_min=0.1):
        self.limit = limit; self.lsmin = ls_conv_min; self.xh = []; self.prev = (False, None)

    def push(self, x, a):
        self.xh = (self.xh + [x])[-3:]; two = False; amp = None
        if len(self.xh) == 3:
            amp = float((self.xh[2] - self.xh[1]).norm(dim=1).max()); back = float((self.xh[2] - self.xh[0]).norm(dim=1).max())
            two = amp > 0 and back <= 0.05 * amp and a >= self.lsmin
        p_two, p_amp = self.prev; self.prev = (two, amp)
        pattern = two and p_two
        return (pattern and amp <= self.limit and p_amp <= self.limit), pattern, amp


class NewtonSolver(S.Solver):
    def __init__(self, model, opts=None):
        o = dict(compile=False, compile_contact=True, dtol=None, etol=None, rtol=None, stop_unconverged=True, max_newton=60, refactor_every=None, ls_conv_min=0.1, max_cuts=6, reg=1e-16, res_abs=0.05, cycle_accept=None, line_search='energy', max_du=0.05, ls_min=0.01, ls_iter=5, contact_band=0.05, ls_max=6,
                 matrix='spd', solve_tol=1e-8, halo=24, threads=2, profile=False,
                 quasi=True, max_ups=15, qn_rho=0.6, qn_grow=2.0, qn_cmax=1e5, rigid_static_kin=True, friction_tangent='consistent', contact_delta=None, contact_delta_dynamic=1e-5, dyn_inc_factor=1,
                 time_points=None, deterministic=False, diverge_guard=None)
        o.update(opts or {}); super().__init__(model, o)
        self._pattern = None; self._ds = None; self._dsP = None; self.tm = {}; self.tn = {}; self._mode = None; self._spd_off = False; self._solvers = {}; self._qn = []; self._fkey = None; self._need_fac = False
        self._mt = _mt_lib(); contact.COMPILE = bool(self.o['compile_contact'])
        if self.o['deterministic']:
            # bit-repeatable runs (plan item V7; default off: about 1.6 times the wall time on the tied production deck and
            # 7 - 15 GB of device memory per factorisation): ordered scatter-adds in torch (a setting of the whole process)
            # and the deterministic kernels of cuDSS, which need the hybrid execute mode off, so no threading layer.
            if not _os.environ.get('CUBLAS_WORKSPACE_CONFIG'):
                raise RuntimeError('deterministic=True needs the environment variable CUBLAS_WORKSPACE_CONFIG=:4096:8, set before the process starts')
            torch.use_deterministic_algorithms(True); self._mt = None
        # width of the contact rounding (contact.smooth_pos; module value: one model per process). Static steps: contact_delta
        # (None: contact.DELTA as loaded, 0.005 mm). Dynamic steps: contact_delta_dynamic (None: as static). See _set_delta.
        self._delta_static = float(contact.DELTA if self.o['contact_delta'] is None else self.o['contact_delta']); contact.DELTA = self._delta_static
        self._dyn_init()
        if self.o['refactor_every'] is None:                              # contact changes the tangent from step to step: full Newton
            self.o['refactor_every'] = 1 if any(p.kind == 'sliding' for p in self.passes) else 8

    # -------------------------------------------------------------- dof map
    def _dofmap(self, x):
        N = self.m['N']; dev = self.dev
        freeN = ~(self.fixed | self.is_rigid[:, None])                      # (N, 3)
        nf = int(freeN.sum()); col = -torch.ones(N, 3, dtype=torch.long, device=dev)
        col[freeN] = torch.arange(nf, device=dev)
        rows, cols, vals = [torch.nonzero(freeN.reshape(-1))[:, 0]], [col[freeN]], [torch.ones(nf, dtype=DT, device=dev)]
        nd = nf; self.rcols = {}
        for k, rb in self.rb.items():
            mode = self.rmode[k]
            allowed = [mode[d] in ('free', 'force') for d in ('x', 'y', 'z')] + [mode[d] in ('free', 'force') for d in ('Rx', 'Ry', 'Rz')]
            jB = self._joint_geom(k)[4] if k in self.joint else None
            if jB is not None: allowed[3:] = [True, True, False]             # joint: rotation columns 3, 4 = the two admissible directions
            idx = [i for i in range(6) if allowed[i]]
            if not idx: continue
            cmap = {i: nd + a for a, i in enumerate(idx)}; nd += len(idx); self.rcols[k] = cmap
            nodes = rb['nodes']; r = x[nodes] - rb['c']
            for d in range(3):
                if d in cmap:
                    rows.append(3 * nodes + d); cols.append(torch.full_like(nodes, cmap[d])); vals.append(torch.ones(len(nodes), dtype=DT, device=dev))
            # dx = dtheta x r  ->  dx_d = sum_e eps_{d e f}... written out
            if jB is not None:                                                # dx = t x r for each admissible direction t
                for a in (0, 1):
                    v = torch.linalg.cross(jB[a].expand_as(r), r, dim=-1)
                    for d in range(3): rows.append(3 * nodes + d); cols.append(torch.full_like(nodes, cmap[3 + a])); vals.append(v[:, d])
                continue
            M = {(0, 1): r[:, 2], (0, 2): -r[:, 1], (1, 0): -r[:, 2], (1, 2): r[:, 0], (2, 0): r[:, 1], (2, 1): -r[:, 0]}
            for (d, e), v in M.items():
                if 3 + e in cmap:
                    rows.append(3 * nodes + d); cols.append(torch.full_like(nodes, cmap[3 + e])); vals.append(v)
        R_, C_, V_ = torch.cat(rows), torch.cat(cols), torch.cat(vals)
        self.P = csp.coo_matrix((_to_cp(V_), (_to_cp(R_), _to_cp(C_))), shape=(3 * N, nd)).tocsr()
        self.PT = self.P.T.tocsr()
        self.freeN, self.colN, self.nd, self.nf = freeN, col, nd, nf

    # -------------------------------------------------------------- tangent
    def _tangent_params(self, g):
        """(parameters of kern.elem_tangent, constant material moduli or None) of one element group."""
        p = g.prm; extra = None
        if g.kind == 'neo': prm = (p['mu'], p['lam'])
        elif g.kind == 'ortho':
            prm = (p['A'], g.mu_t, g.lam_t)
            if getattr(g, 'Dmat', None) is None: g.Dmat = kern.ortho_moduli(p['A'], g.mu_t, g.lam_t)
            extra = g.Dmat
        elif g.kind == 'hmfib': prm = (p['mu'], p['lam'], p['beta'], p['a0'], p['ksi0'], p['alpha0'], p['fbeta0'], p['a1'], p['ksi1'], p['alpha1'], p['fbeta1'])
        elif g.kind == 'gentps': prm = (g.V0, p['G'], p['k'], p['Jm'], self._Fp(g))
        else: raise NotImplementedError(g.kind)
        return prm, extra

    def _tick(self, key, t0):
        """accumulate wall time under key (GPU-synchronised when opts['profile'])."""
        if self.o.get('profile'): torch.cuda.synchronize(); cp.cuda.Stream.null.synchronize()
        self.tm[key] = self.tm.get(key, 0.0) + _time.time() - t0; self.tn[key] = self.tn.get(key, 0) + 1

    def _blocks(self, nodes):
        """(rows, cols) of the dense element blocks K[e, a, i, b, j] of the node lists (E, n), flattened like K.reshape(-1)."""
        E_, n = nodes.shape
        dof = (3 * nodes[:, :, None] + torch.arange(3, device=self.dev)).reshape(E_, 3 * n)
        return dof[:, :, None].expand(E_, 3 * n, 3 * n).reshape(-1), dof[:, None, :].expand(E_, 3 * n, 3 * n).reshape(-1)

    def _static_values(self, x):
        """tangent values of the blocks whose sparsity never changes (element groups in order, then the springs)."""
        V = []; cm = 0.0
        if getattr(self, 'dyn', None):                                    # dynamic step: + alpha_m M / (beta dt^2)
            cm = self.dyn[0] / (self.dyn[1] * self.dt_inc ** 2); I3 = torch.eye(3, dtype=DT, device=self.dev)
        for gi, g in enumerate(self.groups):
            prm, extra = self._tangent_params(g)
            K = kern.elem_tangent(g.kind, x[g.conn], g.G, g.w, prm, extra)                    # internal force tangent (E, n, 3, n, 3)
            if cm: K = K + cm * self._Me[gi][:, :, None, :, None] * I3[None, None, :, None, :]
            V.append(K.reshape(-1))
        if self.spr is not None:
            sp = self.spr; d = x[sp['j']] - x[sp['i']]; L = d.norm(dim=-1); n = d / L[:, None]
            ys = sp['ys']; S_ = ys.shape[1]; DL = L - sp['L0']
            u = ((DL - sp['x0'][sp['cid']]) / sp['dx'][sp['cid']]).clamp(0, S_ - 2); k0 = u.floor().long()
            flat = ys.reshape(-1); base = sp['cid'] * S_
            Fm = flat[base + k0] + (flat[base + k0 + 1] - flat[base + k0]) * (u - k0)
            kt = (flat[base + k0 + 1] - flat[base + k0]) / sp['dx'][sp['cid']]
            I = torch.eye(3, dtype=DT, device=self.dev)
            Kab = kt[:, None, None] * n[:, :, None] * n[:, None, :] + (Fm / L)[:, None, None] * (I - n[:, :, None] * n[:, None, :])
            Kp = torch.zeros(len(L), 2, 3, 2, 3, dtype=DT, device=self.dev)
            Kp[:, 0, :, 0], Kp[:, 1, :, 1], Kp[:, 0, :, 1], Kp[:, 1, :, 0] = Kab, Kab, -Kab, -Kab
            V.append(Kp.reshape(-1))
        return torch.cat(V)

    def _static_keys(self):
        """row * 3N + col of every static block entry, in the order of _static_values (computed once)."""
        if getattr(self, '_skeys', None) is None:
            N3 = 3 * self.m['N']; K_ = []
            for g in self.groups:
                R, C = self._blocks(g.conn); K_.append(R * N3 + C)
            if self.spr is not None:
                R, C = self._blocks(torch.stack([self.spr['i'], self.spr['j']], 1)); K_.append(R * N3 + C)
            self._skeys = torch.cat(K_)
        return self._skeys

    def _dynamic_entries(self, x):
        """COO entries of the blocks whose node lists move with the solution (contact pairs) or that switch on and off."""
        R, C, V = [], [], []; FL = []; FR = []; PS = []; PT = []; PN = []; nonsym = self._nonsym()
        def add_blocks(nodes, K):                          # nodes (E, n), K (E, n, 3, n, 3)
            r, c = self._blocks(nodes); R.append(r); C.append(c); V.append(K.reshape(-1))
        for p in self.passes:
            psf = 1.0 if p.plc is None else self.lc(p.plc)
            if psf == 0 or (p.kind == 'tied' and (p.tie_off is None or self.t < p.init_time - 1e-12)): continue
            if p.pt:                                                      # slave side at the facet integration points: exact tangent of
                G = (p.SW, p.DR, p.DS, p.GW, p.eps * psf)                 # the force of each point on its 4 facet nodes + 3 master nodes
                if p.kind == 'tied': PT.append((torch.cat([p.SN, p.anchor_tri], 1), *G, p.anchor_L, p.tie_off, p.anchor_ok.to(DT)))
                elif p.mu == 0 and p.sn:                                  # contact direction of the slave facet
                    tri = p.project(x)[0]
                    PN.append((torch.cat([p.SN, tri], 1), *G, torch.full_like(p.eps, p.R), p.lam * psf, torch.full_like(p.eps, p.l0)))
                elif p.mu == 0:
                    tri, L, q, nrm, d = p.project(x); vn = p.vertex_normals(x)
                    PS.append((torch.cat([p.SN, tri], 1), *G, torch.full_like(p.eps, p.R), p.lam * psf, vn[tri[:, 0]], vn[tri[:, 1]], vn[tri[:, 2]], torch.full_like(p.eps, p.l0)))
                else: raise NotImplementedError('friction tangent with contact_points="gauss"')
                continue
            k = p.k * psf
            if p.kind == 'tied':
                tri, L = p.anchor_tri, p.anchor_L; M = torch.eye(3, dtype=DT, device=self.dev).expand(len(k), 3, 3)
                act = p.anchor_ok.to(DT)
            elif p.mu == 0:                                               # frictionless: exact tangent (normal, its rotation,
                tri, L, q, nrm, d = p.project(x)                          # projection point) by forward-mode autodiff,
                vn = p.vertex_normals(x)
                FL.append((torch.cat([p.s[:, None], tri], 1), k, torch.full_like(k, p.R), p.lam * psf, vn[tri[:, 0]], vn[tri[:, 1]], vn[tri[:, 2]],
                           torch.full_like(k, p.l0)))                     # all passes in one call
                continue
            elif self.o['friction_tangent'] == 'consistent':             # Coulomb friction: exact tangent of the branch taken
                tri, L, q, nrm, d = p.project(x)                          # (stick / slip / open), non-symmetric, by autodiff
                vn = p.vertex_normals(x)
                FR.append((torch.cat([p.s[:, None], tri, p.anchor_tri], 1), k, torch.full_like(k, p.R), p.lam * psf, vn[tri[:, 0]], vn[tri[:, 1]], vn[tri[:, 2]],
                           torch.full_like(k, p.l0), torch.full_like(k, float(p.mu)), p.anchor_L, p.anchor_ok))
                continue
            else:                                                         # old approximation: stick stiffness on every node in the band
                tri, L, q, nrm, d = p.project(x)
                g = ((q - x[p.s]) * nrm).sum(-1)
                act = ((g > -self.o['contact_band']) & (d < p.R)).to(DT)
                M = torch.eye(3, dtype=DT, device=self.dev).expand(len(k), 3, 3) if p.mu > 0 else nrm[:, :, None] * nrm[:, None, :]
            wv = torch.cat([torch.ones(len(k), 1, dtype=DT, device=self.dev), -L], 1)            # slave, master a, b, c
            Kc = (k * act)[:, None, None, None, None] * wv[:, :, None, None, None] * wv[:, None, None, :, None] * M[:, None, :, None, :]
            add_blocks(torch.cat([p.s[:, None], tri], 1), Kc)
        if FL:
            nodes, kk, RR, ll, nA, nB, nC, l0 = (torch.cat([f[i] for f in FL]) for i in range(8))
            xe = x[nodes]
            T = torch.eye(12, dtype=DT, device=self.dev).reshape(12, 1, 4, 3).expand(12, len(kk), 4, 3)
            dK = torch.func.vmap(lambda t: torch.func.jvp(lambda y: contact.pair_forces(y, kk, RR, ll, nA, nB, nC, l0), (xe,), (t,))[1])(T)
            Kc = -dK.permute(1, 2, 3, 0).reshape(len(kk), 12, 12)
            if self.o['matrix'] != 'general' and not nonsym: Kc = 0.5 * (Kc + Kc.transpose(1, 2))   # the interpolated-normal law is not conservative:
            add_blocks(nodes, Kc.reshape(len(kk), 4, 3, 4, 3))                         # symmetric part only (quasi-Newton absorbs the rest)
        if FR:
            nodes, kk, RR, ll, nA, nB, nC, l0, mu, aL, aok = (torch.cat([f[i] for f in FR]) for i in range(11))
            xe = x[nodes]
            T = torch.eye(21, dtype=DT, device=self.dev).reshape(21, 1, 7, 3).expand(21, len(kk), 7, 3)
            dK = torch.func.vmap(lambda t: torch.func.jvp(lambda y: contact.pair_forces_fric(y, kk, RR, ll, nA, nB, nC, l0, mu, aL, aok), (xe,), (t,))[1])(T)
            Kc = -dK.permute(1, 2, 3, 0).reshape(len(kk), 21, 21)
            if not nonsym: Kc = 0.5 * (Kc + Kc.transpose(1, 2))
            add_blocks(nodes, Kc.reshape(len(kk), 7, 3, 7, 3))
        for lst, fn in ((PS, contact.pair_forces_pt), (PN, contact.pair_forces_ptn), (PT, contact.pair_tied_pt)):
            if not lst: continue
            args = [torch.cat([f[i] for f in lst]) for i in range(len(lst[0]))]; nodes, rest = args[0], args[1:]
            xe = x[nodes]; ne = len(nodes)
            T = torch.eye(21, dtype=DT, device=self.dev).reshape(21, 1, 7, 3).expand(21, ne, 7, 3)
            dK = torch.func.vmap(lambda t: torch.func.jvp(lambda y: fn(y, *rest), (xe,), (t,))[1])(T)
            Kc = -dK.permute(1, 2, 3, 0).reshape(ne, 21, 21)
            if self.o['matrix'] != 'general' and not nonsym: Kc = 0.5 * (Kc + Kc.transpose(1, 2))
            add_blocks(nodes, Kc.reshape(ne, 7, 3, 7, 3))
        for Pq in self.pressure:                                          # follower pressure: load stiffness (non-symmetric)
            pv = Pq['scale'] * self.lc(Pq['lc'])
            if pv == 0: continue
            xq = x[Pq['q']]; cols = []
            for b in range(4):
                for j in range(3):
                    t = torch.zeros_like(xq); t[:, b, j] = 1.0
                    cols.append(-torch.func.jvp(lambda y: S.Solver.pressure_q(y, pv), (xq,), (t,))[1])
            add_blocks(Pq['q'], torch.stack(cols, -1).reshape(xq.shape[0], 4, 3, 4, 3))
        if not R: return None
        return torch.cat(R), torch.cat(C), torch.cat(V)

    def _halo_keys(self, x):
        """pattern entries reserved for contact: each slave node against its opts['halo'] nearest master nodes (both
        directions), so that a contact pair that moves to a neighbouring facet does not change the sparsity pattern."""
        N3 = 3 * self.m['N']; out = [torch.zeros(0, dtype=torch.long, device=self.dev)]; o3 = torch.arange(3, device=self.dev)
        for p in self.passes:
            if p.kind == 'tied' or not self.o['halo']: continue
            mn = torch.unique(p.tri); d = torch.cdist(x[p.s], x[mn])
            near = mn[torch.topk(d, min(self.o['halo'], len(mn)), largest=False).indices]            # (n, h)
            a = (3 * p.s[:, None, None, None] + o3[None, None, :, None]).expand(-1, near.shape[1], 3, 3)
            b = (3 * near[:, :, None, None] + o3[None, None, None, :]).expand(-1, -1, 3, 3)
            out += [(a * N3 + b).reshape(-1), (b * N3 + a).reshape(-1)]
            if p.fric and self.o['friction_tangent'] == 'consistent':     # stick point on another facet than the contact point:
                dm = torch.cdist(x[mn], x[mn])                            # master node against its nearest master nodes
                nm = mn[torch.topk(dm, min(self.o['halo'], len(mn)), largest=False).indices]
                a = (3 * mn[:, None, None, None] + o3[None, None, :, None]).expand(-1, nm.shape[1], 3, 3)
                b = (3 * nm[:, :, None, None] + o3[None, None, None, :]).expand(-1, -1, 3, 3)
                out += [(a * N3 + b).reshape(-1), (b * N3 + a).reshape(-1)]
        return torch.cat(out)

    def _entries(self, x):
        """COO entries (rows, cols, vals) of the full 3N x 3N tangent (reference path; _assemble uses the cached pattern)."""
        N3 = 3 * self.m['N']; k = self._static_keys(); R, C, V = [k // N3], [k % N3], [self._static_values(x)]
        d = self._dynamic_entries(x)
        if d is not None: R.append(d[0]); C.append(d[1]); V.append(d[2])
        return torch.cat(R), torch.cat(C), torch.cat(V)

    def _assemble(self, x):
        """reduced tangent P^T K P (CSR). The sparsity pattern is cached: static blocks keep their positions; the contact
        blocks are looked up in it and the pattern only grows (union) when a new node pair appears, so cuDSS re-plans rarely."""
        t0 = _time.time(); N3 = 3 * self.m['N']
        if self.rcols: self._dofmap(x)                                    # rigid lever arms follow the rotation
        Vs = self._static_values(x); d = self._dynamic_entries(x)
        kd = None if d is None else d[0] * N3 + d[1]
        pat = self._pattern; pos = None
        if pat is not None and kd is not None:
            pos = torch.searchsorted(pat['uk'], kd).clamp_max(len(pat['uk']) - 1)
            if not bool((pat['uk'][pos] == kd).all()): pat = None
        if pat is None:
            keys = [self._static_keys(), self._halo_keys(x)] + ([kd] if kd is not None else []) + ([self._pattern['uk']] if self._pattern is not None else [])
            self.n_patterns = getattr(self, 'n_patterns', 0) + 1
            uk = torch.unique(torch.cat(keys))
            rows = uk // N3; indptr = torch.zeros(N3 + 1, dtype=torch.long, device=self.dev)
            indptr.index_add_(0, rows + 1, torch.ones_like(rows)); indptr = indptr.cumsum(0)
            pat = self._pattern = dict(uk=uk, inv=torch.searchsorted(uk, self._static_keys()), cols=_to_cp(uk % N3), indptr=_to_cp(indptr))
            if kd is not None: pos = torch.searchsorted(uk, kd)
        data = torch.zeros(len(pat['uk']), dtype=DT, device=self.dev); data.index_add_(0, pat['inv'], Vs)
        if kd is not None: data.index_add_(0, pos, d[2])
        self._tick('tangent entries', t0); t0 = _time.time()
        K = csp.csr_matrix((_to_cp(data), pat['cols'], pat['indptr']), shape=(N3, N3))
        Kr = (self.PT @ K @ self.P).tocsr()
        Kg = self._rigid_geo(x)
        if Kg is not None: Kr = (Kr + Kg).tocsr()
        Km = self._rigid_mass() if getattr(self, 'dyn', None) else None
        if Km is not None: Kr = (Kr + Km).tocsr()
        Kr.sum_duplicates(); Kr.sort_indices()
        dg = Kr.diagonal(); reg = self.o['reg'] * float(cp.abs(dg).max())
        Kr = (Kr + csp.identity(Kr.shape[0], dtype=np.float64, format='csr') * reg).tocsr(); Kr.sort_indices()
        self._tick('tangent reduce', t0)
        return Kr

    def _rigid_geo(self, x):
        """geometric stiffness of the rigid-body rotation dofs: the rigid nodes carry large individual forces (prestrain,
        reactions), and rotating the body turns them; with g = J(u)^T r(x(u)), K_red = J^T K J - H.r with
        (H.r)_ab = sum_i [ (f_b r_a + f_a r_b) / 2 - (r . f) delta_ab ], r_i = x_i - c, f_i = residual force on node i."""
        rr_all = None; R_, C_, V_ = [], [], []
        for k, cmap in self.rcols.items():
            rot = [i for i in (3, 4, 5) if i in cmap]
            if not rot: continue
            if rr_all is None: rr_all = self.residual(x)
            rb = self.rb[k]; r = x[rb['nodes']] - rb['c']; f = rr_all[rb['nodes']]
            A = r.T @ f                                                   # A[a, b] = sum r_a f_b
            if k in self.joint:
                # the body carries the joint moment, so sum r x f is not zero and A is not symmetric: the exact derivative of
                # the moment is used, -(A - tr A I), in the admissible directions t1, t2; and t2 = n x va turns with the
                # body: (dt2 / dq_k) . m = dn_k . (va x m), dn_k = (I - n n^T) (vb (t_k . va) - t_k (vb . va)) / |vb x va|.
                va, vb, n, nn, B = self._joint_geom(k)
                m = torch.linalg.cross(r, f, dim=-1).sum(0) + self._rigid_targets(k)[1]
                if getattr(self, 'dyn', None): m = m + self._rigid_inertia(rb)[1]
                Kj = -(B @ (A - torch.trace(A) * torch.eye(3, dtype=DT, device=self.dev)) @ B.T); vam = torch.linalg.cross(va, m)
                for b in (0, 1):
                    dn = vb * (B[b] @ va) - B[b] * (vb @ va); dn = (dn - n * (n @ dn)) / nn
                    Kj[1, b] = Kj[1, b] - dn @ vam
                if not (self.o['matrix'] == 'general' or self._nonsym()): Kj = 0.5 * (Kj + Kj.T)
                for a in (0, 1):
                    for b in (0, 1): R_.append(cmap[3 + a]); C_.append(cmap[3 + b]); V_.append(Kj[a, b])
                continue
            H = 0.5 * (A + A.T) - torch.trace(A) * torch.eye(3, dtype=DT, device=self.dev)
            for a in rot:
                for b in rot:
                    R_.append(cmap[a]); C_.append(cmap[b]); V_.append(-H[a - 3, b - 3])
        if not R_: return None
        return csp.coo_matrix((_to_cp(torch.stack(V_)), (cp.asarray(R_), cp.asarray(C_))), shape=(self.nd, self.nd)).tocsr()

    def _nonsym(self):
        """True while a term with a non-symmetric tangent is active (follower pressure, Coulomb friction)."""
        if any(Pq['scale'] * self.lc(Pq['lc']) != 0 for Pq in self.pressure): return True
        return self.o['friction_tangent'] == 'consistent' and any(p.kind == 'sliding' and p.fric and p.mu > 0 and (p.plc is None or self.lc(p.plc) != 0) for p in self.passes)

    def _factor(self, x):
        Kr = self._assemble(x)
        if self.o['matrix'] == 'general' or self._nonsym(): mode = 'general'
        else: mode = 'spd' if (self.o['matrix'] == 'spd' and not self._spd_off) else 'symmetric'
        self._factor_mode(Kr, mode)

    def _factor_mode(self, Kr, mode):
        """numeric factorisation in the given mode (spd: Cholesky, symmetric: LDL^T, both on the upper triangle; general: LU).
        One cuDSS solver object per mode is kept; its plan (reordering + symbolic step) is reused while the sparsity pattern
        is unchanged, so falling back to a safer mode and returning costs no new plan."""
        e = self._solvers.get(mode); self._Kr = Kr; self._mode = mode
        same = (e is not None and e['shape'] == Kr.shape and e['nnz'] == Kr.nnz
                and bool(cp.all(e['indptr'] == Kr.indptr)) and bool(cp.all(e['indices'] == Kr.indices)))
        if same:
            e['A'].data[...] = Kr.data if mode == 'general' else Kr.data[e['umask']]      # in-place value update
        else:
            t0 = _time.time()
            if e is not None: e['ds'].free()
            if self.o['deterministic']:                                   # all-on-device factors (7 - 15 GB each for the production
                for m_ in [m_ for m_ in self._solvers if m_ != mode]:     # deck): keep the solver of one matrix type only
                    self._solvers.pop(m_)['ds'].free()
            self._free_gpu_pools()                                        # a new plan follows: give cached blocks back first
            n = Kr.shape[0]; e = dict(shape=Kr.shape, nnz=Kr.nnz, indptr=Kr.indptr.copy(), indices=Kr.indices.copy(), b=cp.zeros(n, dtype=np.float64))
            if mode == 'general': e['A'] = Kr.copy(); typ, view = _MT.GENERAL, _VT.FULL
            else:
                rows = cp.repeat(cp.arange(n, dtype=Kr.indices.dtype), cp.diff(Kr.indptr).tolist())
                up = Kr.indices >= rows; e['umask'] = cp.nonzero(up)[0]
                iu = cp.zeros(n + 1, dtype=Kr.indptr.dtype); iu[1:] = cp.cumsum(cp.bincount(rows[up], minlength=n))
                e['A'] = csp.csr_matrix((Kr.data[e['umask']], Kr.indices[e['umask']], iu), shape=Kr.shape)
                typ, view = (_MT.SPD if mode == 'spd' else _MT.SYMMETRIC), _VT.UPPER
            e['ds'] = DirectSolver(e['A'], e['b'], options=DirectSolverOptions(sparse_system_type=typ, sparse_system_view=view, multithreading_lib=self._mt))
            if self._mt: e['ds'].plan_config.host_nthreads = int(self.o['threads'])
            if self.o['deterministic']:
                from nvmath.bindings import cudss as _cd
                v = np.ones((1,), dtype=_cd.get_config_param_dtype(_cd.ConfigParam.DETERMINISTIC_MODE))
                _cd.config_set(e['ds'].config_ptr, _cd.ConfigParam.DETERMINISTIC_MODE, v.ctypes.data, v.dtype.itemsize)
                w = np.zeros_like(v); sz = np.zeros((1,), dtype=np.uint64)
                _cd.config_get(e['ds'].config_ptr, _cd.ConfigParam.DETERMINISTIC_MODE, w.ctypes.data, w.dtype.itemsize, sz.ctypes.data); assert int(w[0]) == 1
            self._retry_alloc(e['ds'].plan); self.n_plans = getattr(self, 'n_plans', 0) + 1; self._solvers[mode] = e
            self._tick('cuDSS plan', t0)
        self._ds = e['ds']; self._b = e['b']
        t0 = _time.time(); self._retry_alloc(self._ds.factorize); self._tick('cuDSS factorize', t0)

    @staticmethod
    def _free_gpu_pools():
        cp.get_default_memory_pool().free_all_blocks(); torch.cuda.empty_cache()

    def _retry_alloc(self, f):
        """cuDSS step with one retry after an allocation failure. The pattern of a friction deck changes several hundred
        times in a run; the blocks cached by the cupy and torch pools then leave cuDSS without memory on a shared GPU
        (ALLOC_FAILED at t 3.9 of the production deck, 2026-12-13, twice)."""
        try: return f()
        except Exception as ex:
            if 'ALLOC_FAILED' not in repr(ex): raise
            self._free_gpu_pools(); self.n_alloc_retries = getattr(self, 'n_alloc_retries', 0) + 1
            return f()

    def _qn_solve(self, g, fresh):
        """du = (BFGS-updated inverse tangent) g: K_k^-1 = A_k^T ... A_1^T K_0^-1 A_1 ... A_k, A_i = I + v_i w_i^T."""
        self._fresh_solve = fresh
        if not self._qn: return self._solve(g)
        tmp = g.clone()
        for v, w in reversed(self._qn): tmp += v * float(w @ tmp)
        u = self._solve(tmp)
        for v, w in self._qn: u += w * float(v @ u)
        return u

    def _solve(self, g):
        """K du = g with the current factors. The answer is checked against the matrix (one product): a Cholesky or LDL^T
        factorisation of a matrix that is not positive definite / badly pivoted is repeated in the next safer mode."""
        t0 = _time.time(); gc = _to_cp(g)
        while True:
            self._b[...] = gc; du = cp.asarray(self._ds.solve())
            if self._mode == 'general' or not self.o['solve_tol'] or not getattr(self, '_fresh_solve', True): break
            rr = float(cp.linalg.norm(self._Kr @ du - gc)) / max(float(cp.linalg.norm(gc)), 1e-300)
            if rr == rr and rr <= self.o['solve_tol']: break
            nxt = 'symmetric' if self._mode == 'spd' else 'general'
            if self._mode == 'spd': self._spd_off = True
            self.n_fallback = getattr(self, 'n_fallback', 0) + 1
            if self.o['log_every']: print(f'    linear solve check failed in mode {self._mode} (rel. residual {rr:.2e}): refactor as {nxt}', flush=True)
            self.fallbacks = getattr(self, 'fallbacks', []) + [(self.t, self._mode, rr)]
            self._factor_mode(self._Kr, nxt)
        du = _to_t(du).clone(); self._tick('cuDSS solve', t0)
        return du

    # -------------------------------------------------------------- residual in reduced dofs
    def _gres(self, x):
        """residual in the reduced dofs (= P^T r, written out: free node dofs, then force / moment sums of the rigid bodies)."""
        t0 = _time.time(); r = self.residual(x)
        g = torch.zeros(self.nd, dtype=DT, device=self.dev); g[:self.nf] = r[self.freeN]
        for k, rb in self.rb.items():                                         # reactions / applied loads (bookkeeping)
            rr = x[rb['nodes']] - rb['c']; fn = r[rb['nodes']]
            Fr = fn.sum(0); Mr = torch.cross(rr, fn, dim=-1).sum(0)
            Fa, Ma = self._rigid_targets(k)
            rb['F'], rb['M'] = -Fr, -Mr; rb['Rf'], rb['Rm'] = Fr + Fa, Mr + Ma
            if getattr(self, 'dyn', None) and k in self.rcols:
                Fi, Mi = self._rigid_inertia(rb); rb['Rf'] = rb['Rf'] + Fi; rb['Rm'] = rb['Rm'] + Mi
            if k in self.joint:
                # reduced moment equations in the admissible directions; the part of the moment residual along the
                # constraint normal is what the joint carries. FEBio logs m_M = L (vb x va) (rigid_connector_data) and
                # adds it to the body's reaction moment: 'Mj' is that vector, 'M' the body's moment with it.
                va, vb, n, nn, B = self._joint_geom(k); rb['Mj'] = n * (n @ rb['Rm']); rb['M'] = rb['M'] + rb['Mj']
                for i, c in self.rcols.get(k, {}).items(): g[c] = rb['Rf'][i] if i < 3 else B[i - 3] @ rb['Rm']
                continue
            for i, c in self.rcols.get(k, {}).items():
                g[c] = rb['Rf'][i] if i < 3 else rb['Rm'][i - 3]
        self._tick('residual', t0)
        return g, r

    def _node_dmax(self, x, du):
        """largest node displacement (mm) of the reduced step du."""
        d = torch.zeros(self.m['N'], 3, dtype=DT, device=self.dev); fN = self.freeN
        d[fN] = du[self.colN[fN]]
        for k, cmap in self.rcols.items():
            rb = self.rb[k]; t = torch.zeros(3, dtype=DT, device=self.dev); w = torch.zeros(3, dtype=DT, device=self.dev)
            if k in self.joint:
                B = self._joint_geom(k)[4]
                for i, c in cmap.items():
                    if i < 3: t[i] = du[c]
                    else: w = w + du[c] * B[i - 3]
            else:
                for i, c in cmap.items(): (t if i < 3 else w)[i % 3] = du[c]
            rr = x[rb['nodes']] - rb['c']
            d[rb['nodes']] = t + torch.cross(w.expand_as(rr), rr, dim=-1)
        return float(d.norm(dim=1).max())

    def _update(self, x, du, a):
        x = x.clone(); fN = self.freeN
        x[fN] = x[fN] + a * du[self.colN[fN]]
        saved = {k: (rb['c'].clone(), rb['R'].clone()) for k, rb in self.rb.items()}
        for k, cmap in self.rcols.items():
            rb = self.rb[k]; t = torch.zeros(3, dtype=DT, device=self.dev); w = torch.zeros(3, dtype=DT, device=self.dev)
            if k in self.joint:
                B = self._joint_geom(k)[4]
                for i, c in cmap.items():
                    if i < 3: t[i] = a * du[c]
                    else: w = w + a * du[c] * B[i - 3]
            else:
                for i, c in cmap.items():
                    (t if i < 3 else w)[i % 3] = a * du[c]
            rb['c'] = rb['c'] + t; rb['R'] = rotvec_to_R(w) @ rb['R']
        self._prescribe_rigid()
        self._apply_rigid(x)
        return x, saved

    def _prescribe_rigid(self):
        for k, rb in self.rb.items():
            mode = self.rmode[k]
            for d, i in TRA.items():
                if mode[d] in ('fixed', 'presc'):
                    if mode[d] == 'fixed': tgt = 0.0
                    else: b = self.rval[k][d]; tgt = b.get('ref', 0.0) + b['scale'] * self.lc(b['lc'])
                    rb['c'][i] = rb['com0'][i] + tgt
            if k in self.joint: self._joint_project(k); continue
            nrot = sum(mode[d] in ('fixed', 'presc') for d in ROT)
            if nrot == 0: continue
            if nrot < 3:                                                  # was skipped silently before 2026-12-13 (plan item P1)
                raise NotImplementedError(f"rigid body {rb['name']}: rotation fixed / prescribed on {nrot} of 3 axes is not supported")
            pres = [self.rval[k][d] for d in ROT if mode[d] == 'presc']
            w = torch.tensor([0.0 if mode[d] == 'fixed' else self.rval[k][d]['scale'] * self.lc(self.rval[k][d]['lc']) for d in ROT], dtype=DT, device=self.dev)
            if any(b.get('relative') for b in pres):
                # FEBio composes the increments of the prescribed rotation vector on the orientation at activation; for a
                # rotation about one fixed axis this is R = exp(w) R_ref. Several driven axes at once are path dependent.
                if not all(b.get('relative') for b in pres) or len(pres) < 3 or sum(b['scale'] != 0 for b in pres) > 1:
                    raise NotImplementedError(f"rigid body {rb['name']}: relative prescribed rotation needs all three axes relative and one driven axis")
                rb['R'] = rotvec_to_R(w) @ pres[0]['R_ref']
            else:
                rb['R'] = rotvec_to_R(w)

    # -------------------------------------------------------------- rigid joint (FEBio 'generic rigid joint', one prescribed rotation)
    def _joint_geom(self, k):
        """constraint c = va . vb - cos(pi / 2 + dc) of body k (FEGenericRigidJoint; va fixed in space, vb = R eb turns with
        the body). A rotation increment dw of the body changes c by (vb x va) . dw. Returns va, vb, the unit normal n of
        the constraint in the space of rotation increments, |vb x va|, and the two admissible directions (rows) t1 = va,
        t2 = n x va. The joint has no multiplier here: the body keeps two rotation unknowns (t1, t2) and is turned back
        onto the constraint after every update (_joint_project), so c = 0 at every iterate."""
        j = self.joint[k]; va = j['va']; vb = self.rb[k]['R'] @ j['eb']
        nv = torch.linalg.cross(vb, va); nn = nv.norm(); n = nv / nn
        return va, vb, n, nn, torch.stack([va, torch.linalg.cross(n, va)])

    def _joint_project(self, k):
        """turn the body about n so that the angle between va and vb is pi / 2 + dc(t) (a turn about n = (vb x va) / |.| by a
        positive angle moves vb towards va)."""
        j = self.joint[k]; rb = self.rb[k]; va, vb, n, nn, B = self._joint_geom(k)
        ang = torch.atan2(nn, va @ vb); dc = j['scale'] * self.lc(j['lc'])
        rb['R'] = rotvec_to_R(n * (ang - (np.pi / 2 + dc))) @ rb['R']

    # -------------------------------------------------------------- dynamic steps (FEBio FESolidSolver2 time integration)
    def _dyn_params(self, ctl):
        """(alpha_m, beta, gamma) of a dynamic step, as FESolidSolver2::Init derives them from rhoi; None for a static step.
        rhoi in [0, 1]: generalized alpha (alpha_f = 1 / (1 + rhoi), alpha_m = (2 - rhoi) / (1 + rhoi)); rhoi -1 or the
        default -2: Newmark with alpha 1. Only alpha_f = 1 is implemented (rhoi 0, -1, -2): forces at the end of the step."""
        if (ctl or {}).get('analysis', 'static') != 'dynamic': return None
        rhoi = ctl.get('rhoi', -2.0)
        if 0 <= rhoi <= 1: af, am = 1 / (1 + rhoi), (2 - rhoi) / (1 + rhoi)
        elif rhoi in (-1.0, -2.0): af = am = 1.0
        else: raise NotImplementedError(f'rhoi {rhoi}')
        if af != 1.0: raise NotImplementedError(f'rhoi {rhoi}: alpha_f {af} (forces at an intermediate configuration)')
        if rhoi == -2.0: return am, 0.25, 0.5
        return am, (1 + am - af) ** 2 / 4, 0.5 + am - af

    def _dyn_init(self):
        z = lambda *s: torch.zeros(*s, dtype=DT, device=self.dev)
        self.dyn = None; self.dt_inc = None; self.vp = z(self.m['N'], 3); self.ap = z(self.m['N'], 3); self._Me = None
        for k, rb in self.rb.items():
            r = self.m['rigid'][k]; rb['mass'] = r['mass']; rb['moi'] = torch.tensor(r['moi'], dtype=DT, device=self.dev)
            for n in ('vp', 'ap', 'wp', 'alp', 'hp', 'dhp'): rb[n] = z(3)

    def _mass_blocks(self):
        """consistent element mass (E, n, n) of every group, by the element's own integration rule (FEBio
        FEElasticSolidDomain::ElementInertialForce / MassMatrix); prestrained material: density / det(Fp)
        (FEPreStrainUncoupledElastic::Density)."""
        out = []
        for i, g in enumerate(self.groups):
            if g.kind == 'gentps':
                rho = g.rho / torch.linalg.det(self._Fp(g))
            elif self._Me is not None: out.append(self._Me[i]); continue
            else: rho = g.rho
            out.append(torch.einsum('eg,ga,gb->eab', g.w * rho[:, None], g.H, g.H))
        return out

    def _inc_begin(self):
        """start of an increment: the state at the last converged time (FEBio PrepStep)."""
        for rb in self.rb.values(): rb['cp'] = rb['c'].clone(); rb['Rp'] = rb['R'].clone()
        if self.dyn: self._xp = self.x.clone(); self._Me = self._mass_blocks()

    def _nodal_acc(self, x):
        am, beta, gamma = self.dyn; dt = self.dt_inc
        at = (x - self._xp) / (beta * dt * dt) - self.vp / (beta * dt) + self.ap * (1 - 0.5 / beta)
        return at, am * at + (1 - am) * self.ap

    def _inertia(self, x):
        """nodal inertial forces of the deformable elements, - M (alpha_m a_t + (1 - alpha_m) a_p); rigid nodes included
        (their share goes to the rigid-body equations, as in FEBio)."""
        acc = self._nodal_acc(x)[1]; f = torch.zeros_like(x)
        for g, Me in zip(self.groups, self._Me):
            f.index_add_(0, g.conn.reshape(-1), -(Me @ acc[g.conn]).reshape(-1, 3))
        return f

    def _rigid_kin(self, rb):
        """FERigidSolverNew::UpdateRigidBodies: velocity and acceleration of the reference point, angular velocity and
        acceleration (Cayley form of the rotation increment), angular momentum and its rate. FEBio runs this update in
        every analysis type; in a static step the solver's default beta 0.25, gamma 0.5 apply and the rate of angular
        momentum is the backward difference of UpdateRigidBodies, in a dynamic step it is w x h + J alpha
        (FERigidSolverNew::InertialForces, evaluated last). So a rigid body that moved in static steps enters the first
        dynamic step with a velocity and an acceleration (opts['rigid_static_kin'] False starts it from rest instead)."""
        beta, gamma = (self.dyn[1], self.dyn[2]) if self.dyn else (0.25, 0.5)
        dt = self.dt_inc; a = 1.0 / (beta * dt); b = a / dt; c = 1.0 - 0.5 / beta
        at = (rb['c'] - rb['cp']) * b - rb['vp'] * a + rb['ap'] * c
        vt = rb['vp'] + (rb['ap'] * (1 - gamma) + at * gamma) * dt
        q = rb['R'] @ rb['Rp'].T; rv = S.R_to_rotvec(q); th = float(rv.norm())
        vq = rv * (2 * np.tan(th / 2) / th) if th > 1e-12 else rv
        wt = q @ (vq * (a * gamma) - rb['wp'] + (rb['wp'] + rb['alp'] * dt / 2) * (2 - gamma / beta))
        alt = q @ (vq * b - rb['wp'] * a + rb['alp'] * c)
        Jt = rb['R'] @ rb['moi'] @ rb['R'].T; ht = Jt @ wt
        dht = torch.linalg.cross(wt, ht) + Jt @ alt if self.dyn else (ht - rb['hp']) / (gamma * dt) + rb['dhp'] * (1 - 1 / gamma)
        return at, vt, wt, alt, ht, dht

    def _rigid_inertia(self, rb):
        """inertial force and moment (about the reference point) of a rigid body's own mass."""
        am = self.dyn[0]; at, vt, wt, alt, ht, dht = self._rigid_kin(rb)
        return -(am * at + (1 - am) * rb['ap']) * rb['mass'], -(am * dht + (1 - am) * rb['dhp'])

    def _kin_commit(self):
        """a converged increment: velocities and accelerations become the 'previous' values (nodes: dynamic steps only;
        rigid bodies: every step, see _rigid_kin)."""
        if self.dyn:
            am, beta, gamma = self.dyn; at = self._nodal_acc(self.x)[0]
            self.vp = self.vp + (self.ap * (1 - gamma) + at * gamma) * self.dt_inc; self.ap = at
        if self.dyn or self.o['rigid_static_kin']:
            for rb in self.rb.values():
                at, vt, wt, alt, ht, dht = self._rigid_kin(rb)
                rb['vp'], rb['ap'], rb['wp'], rb['alp'], rb['hp'], rb['dhp'] = vt, at, wt, alt, ht, dht

    def residual(self, x):
        r = super().residual(x)
        return r + self._inertia(x) if getattr(self, 'dyn', None) else r

    def _rigid_mass(self):
        """mass terms of the free rigid-body dofs in the reduced tangent: alpha_m m / (beta dt^2) for the translations and
        alpha_m J_t / (beta dt^2) for the rotations (the leading, symmetric part of FERigidSolver::RigidMassMatrix; the
        gyroscopic terms are left to the quasi-Newton updates)."""
        am, beta, gamma = self.dyn; cm = am / (beta * self.dt_inc ** 2); R_, C_, V_ = [], [], []
        for k, cmap in self.rcols.items():
            rb = self.rb[k]; Jt = rb['R'] @ rb['moi'] @ rb['R'].T
            if k in self.joint:                                           # rotation columns 3, 4 = admissible directions: B Jt B^T
                B = self._joint_geom(k)[4]; Jb = B @ Jt @ B.T
                for a_ in cmap:
                    for b_ in cmap:
                        if a_ < 3 and b_ == a_: v = cm * rb['mass']
                        elif a_ >= 3 and b_ >= 3: v = cm * float(Jb[a_ - 3, b_ - 3])
                        else: continue
                        R_.append(cmap[a_]); C_.append(cmap[b_]); V_.append(v)
                continue
            for a_ in cmap:
                for b_ in cmap:
                    if a_ < 3 and b_ == a_: v = cm * rb['mass']
                    elif a_ >= 3 and b_ >= 3: v = cm * float(Jt[a_ - 3, b_ - 3])
                    else: continue
                    R_.append(cmap[a_]); C_.append(cmap[b_]); V_.append(v)
        if not R_: return None
        return csp.coo_matrix((cp.asarray(V_, dtype=np.float64), (cp.asarray(R_), cp.asarray(C_))), shape=(self.nd, self.nd)).tocsr()

    # -------------------------------------------------------------- one load increment
    def relax(self, label=''):
        o = self.o; t0 = _time.time()
        self._inc_begin()
        self._update_fixed_val(); self._update_friction()
        x = torch.where(self.fixed, self.fixed_val, self.x)
        self._prescribe_rigid(); self._apply_rigid(x)
        for p in self.passes:
            if p.kind != 'tied': p.search(x)
            if p.kind == 'sliding' and p.fric: p.set_anchor(x)
        self._dofmap(x)
        g, r = self._gres(x)
        tol = self._tols()
        # absolute floor: the option, or with res_abs='deck' FEBio's min_residual of the step (FEBio tests normR1 < min_residual
        # with normR1 the SQUARED residual norm, FESolidSolver2::Quasin; its default 1e-20 is a floor of 1e-10)
        res_abs = float((getattr(self, 'ctl', None) or {}).get('min_residual') or 1e-20) ** 0.5 if o['res_abs'] == 'deck' else float(o['res_abs'])
        nfac = 0; tot = 0; naug = 0; key = (self.nd, getattr(self, '_step_id', 0)); nonsym = self._nonsym()
        while True:                                                       # augmented Lagrangian passes (FEBio laugon)
            conv = False; it = 0; U = torch.zeros(self.nd, dtype=DT, device=self.dev); why = 'max_newton'
            cyc = False; cyc_amp = None; cw = None
            if o['cycle_accept'] is not None:
                cw = CycleWatch(float(o['cycle_accept']), o['ls_conv_min']); cw.push(x, 1.0)
                if not hasattr(self, 'cycle_log'): self.cycle_log = []
                for e in self.cycle_log: e['open'] = False                    # one log entry per attempt of an increment
            while it < o['max_newton']:
                it += 1; tot += 1
                if o.get('probe'): o['probe'](self, x, g, it)              # verification hook (verify/v05_taylor.py)
                # quasi-Newton (BFGS, as FEBio): the factorisation is kept over iterations and increments; a new one is made
                # when there is none for this dof layout, after max_ups updates, or when the last step contracted poorly
                if self._fkey != key or self._need_fac or len(self._qn) >= o['max_ups'] or not o['quasi'] or nonsym:   # non-symmetric tangent: full Newton
                    self._factor(x); nfac += 1; self._qn = []; self._fkey = key; self._need_fac = False; fresh = True
                else: fresh = False
                du = self._qn_solve(g, fresh)
                gn = float(g.norm()); f_lim = 1.0
                if o['max_du']:                                           # step-length limiter: no node moves more than max_du
                    dmax = self._node_dmax(x, du)                                               # mm per iteration, so a
                    if dmax > o['max_du']: f_lim = o['max_du'] / dmax; du = du * f_lim          # predictor in the soft neutral zone
                                                                                            # cannot jump through the facets
                saved0 = {k: (rb['c'].clone(), rb['R'].clone()) for k, rb in self.rb.items()}
                r0 = float(du @ g)
                a, xn, gnew, r = (self._line_search_none if o['line_search'] == 'none' else self._line_search_energy)(x, du, g)
                gn1 = float(gnew.norm())
                if not (gn1 < 1e6 * max(gn, 1e-12)) or (not fresh and (r0 <= 0 or gn1 > o['qn_grow'] * gn)):
                    if fresh: self._update_back(xn); why = 'diverged'; break   # blow-up (or NaN) with a fresh tangent: the increment fails
                    self._restore_rb(saved0); g, r = self._gres(x)             # stale tangent gave a bad step: discard it, refactor
                    self._need_fac = True; it -= 1; tot -= 1; self.n_rejected = getattr(self, 'n_rejected', 0) + 1; continue
                if it == 1:                                                   # FEBio FESolidSolver2::Quasin initial norms
                    normRi = float(g @ g); normEi = abs(r0)
                ui = a * du; U = U + ui
                normR1 = float(gnew @ gnew); normu = float(ui @ ui); normU = float(U @ U); normE1 = abs(float(ui @ gnew))
                if o['quasi']:                                                # BFGS pair of this step (FEBio BFGSSolver::Update)
                    G_ = g - gnew; H_ = (a * f_lim) * g; dg = float(ui @ G_); dh = float(ui @ H_)
                    rq = dg / dh if dh != 0 else -1.0
                    if rq > 0 and rq**0.5 <= o['qn_cmax']: self._qn.append((-(rq**0.5) * H_ - G_, ui / dg))
                    if (not fresh and gn1 > o['qn_rho'] * gn) or a < o['ls_conv_min']: self._need_fac = True
                x, g = xn, gnew
                if any(p.kind != 'tied' for p in self.passes):
                    moved = False
                    for p in self.passes:
                        if p.kind != 'tied':
                            c0 = p.cand; p.search(x); moved = moved or c0 is None or not torch.equal(c0, p.cand)
                    if moved: g, r = self._gres(x)                            # new candidates can change the projections
                if o['log_every']:
                    print(f'  {label} {"newton" if fresh else "qn"} {it} R {normR1:.2e}/{normRi:.2e} E {normE1:.2e}/{normEi:.2e} u {normu:.2e}/{normU:.2e} a {a:.3f}', flush=True)
                if not (normR1 == normR1 and normu == normu): why = 'NaN'; break
                if cw is not None:                                            # option cycle_accept (class CycleWatch)
                    cyc, two, amp = cw.push(x, a)
                    if two:                                                   # every detected two-state pattern is logged, accepted or not
                        if self.cycle_log and self.cycle_log[-1]['t'] == self.t and self.cycle_log[-1]['open']:
                            e = self.cycle_log[-1]; e['n'] += 1; e['amp_max'] = max(e['amp_max'], amp); e['res_last'] = float(g.norm())
                        else: self.cycle_log.append(dict(t=float(self.t), it_first=it, n=1, amp_first=amp, amp_max=amp, res_first=float(g.norm()), res_last=float(g.norm()), accepted=False, open=True))
                    if cyc: cyc_amp = amp; self.cycle_log[-1]['accepted'] = True
                ok = ((tol['rtol'] <= 0 or normR1 <= tol['rtol'] * normRi) and (tol['dtol'] <= 0 or normu <= tol['dtol']**2 * normU)
                      and (tol['etol'] <= 0 or normE1 <= tol['etol'] * normEi))
                # option diverge_guard=G (None: off; plan items V5 / V20, tied decks): the ratio tests and the cycle rule do not accept
                # an iterate whose residual norm is larger than G times the residual norm at the first iterate of the increment.
                # A deck with rtol = 0 has no residual test, and the displacement and energy ratios can hold on a diverged
                # state (tied design p011: an increment accepted with a residual of 8.5e6 N, the next one failed after 6 cuts).
                # The absolute floor and the 1e-12 residual ratio below accept as before.
                if o['diverge_guard'] is not None and (ok or cyc) and float(g.norm()) > float(o['diverge_guard']) * normRi ** 0.5:
                    if cyc: self.cycle_log[-1]['accepted'] = False
                    ok = False; cyc = False; cyc_amp = None; self.n_guard = getattr(self, 'n_guard', 0) + 1
                # a strongly cut line step makes the displacement / energy norms small without equilibrium (FEBio: s < LSmin)
                # absolute floor: total out-of-balance force <= res_abs (0.05) N over the whole model (loads: 1.5 N m moments, joint
                # forces of tens of N); FEBio's relative norms alone stall when an increment starts almost in equilibrium
                if (ok and a >= o['ls_conv_min']) or normR1 <= 1e-24 * max(normRi, 1e-300) or float(g.norm()) <= res_abs or cyc:
                    # which rule accepted the iterate (report only, plan item V6): 'rel' = displacement / energy / residual ratios,
                    # 'rel+floor' = both hold, 'floor' = only the absolute residual floor, 'tiny' = residual ratio 1e-12
                    rel = bool(ok and a >= o['ls_conv_min']); fl = float(g.norm()) <= res_abs
                    conv_by = 'rel+floor' if rel and fl else 'rel' if rel else 'floor' if fl else 'cycle' if cyc else 'tiny'
                    conv = True; break
            if not conv or not self._augment(naug): break
            naug += 1; g, r = self._gres(x)
        self.x = x
        return dict(iters=tot, augmentations=naug, factorizations=nfac, converged=conv, conv_by=(conv_by if conv else None), seconds=_time.time() - t0, res=float(g.norm()), cycle_amp=(cyc_amp if conv and conv_by == 'cycle' else None),
                    why=None if conv else why)

    def _augment(self, naug):
        """FESlidingElasticInterface::Augment: per contact interface, lam_new = the converged contact pressure force
        (MBRACKET(lam + eps g)); done when |(|lam_new| - |lam|) / |lam_new|| < tolerance and naug >= minaug, or when
        naug >= maxaug. Returns True if multipliers were updated (another Newton pass needed)."""
        more = False; groups = {}
        for p in self.passes:
            if getattr(p, 'laugon', False): groups.setdefault(p.name, []).append(p)
        for name, ps in groups.items():
            psf = 1.0 if ps[0].plc is None else self.lc(ps[0].plc)
            if psf == 0: continue
            new = [p.force_n.clamp_min(0.0) / psf for p in ps]
            L0 = float(sum((p.lam ** 2).sum() for p in ps)) ** 0.5; L1 = float(sum((v ** 2).sum() for v in new)) ** 0.5
            pctn = abs((L1 - L0) / L1) if L1 > 0 else 0.0
            done = (pctn < ps[0].atol and naug >= ps[0].minaug) or naug >= ps[0].maxaug
            if self.o['log_every']: print(f'    augment {name} {naug}: |lam| {L0:.3e} -> {L1:.3e} pctn {pctn:.3e} {"done" if done else ""}', flush=True)
            if not done:
                for p, v in zip(ps, new): p.lam = v
                more = True
        return more

    def _restore_rb(self, saved):
        for k, (c_, R_) in saved.items(): self.rb[k]['c'], self.rb[k]['R'] = c_, R_

    def _update_back(self, xn):
        pass                                                              # the increment is restored by run() from its snapshot

    def _line_search_energy(self, x, du, g):
        """FEBio's line search (FECore/FELineSearch.cpp DoLineSearch), transcribed: energy r(s) = du . R(x + s du);
        accept when |r(s) / r(0)| <= lstol, else the quadratic step update of FEBio, at most ls_iter times, then the step
        with the smallest |r|; below ls_min the step 0.5 is used (FEBio / NIKE3D). Returns (s, x_new, g_new, r_new)."""
        o = self.o; lstol = self._tols()['lstol']
        r0 = float(du @ g); rmin = abs(r0); s = 1.0; smin = s; n = 0
        while True:
            xn, saved = self._update(x, du, s); g1, r = self._gres(xn)
            if s < o['ls_min']:
                self._restore_rb(saved); s = 0.5; xn, saved = self._update(x, du, s); g1, r = self._gres(xn); break
            r1 = float(du @ g1)
            if n == 0 or abs(r1) < rmin: smin, rmin = s, abs(r1)
            rr = 0.0 if abs(r1) < 1e-17 else abs(r1 / r0)
            if rr <= lstol: break
            a = r0 / r1; A = 1 + a * (s - 1); B = a * s * s; D = B * B - 4 * A * B
            if D >= 0:
                s_new = (B + D**0.5) / (2 * A)
                if s_new < 0: s_new = (B - D**0.5) / (2 * A)
                if s_new < 0: s_new = 0.0
            else:
                s_new = 0.5 * B / A
            if not (s_new == s_new) or s_new > 1.0: s_new = 0.5 if not (s_new == s_new) else 1.0   # A ~ 0 gives inf / NaN
            n += 1
            if n >= o['ls_iter']:
                self._restore_rb(saved); s = smin; xn, saved = self._update(x, du, s); g1, r = self._gres(xn); break
            self._restore_rb(saved); s = s_new
        return s, xn, g1, r

    def _line_search_none(self, x, du, g):
        """full step, option line_search='none' (diagnosis only: the production deck diverges without a line search)."""
        xn, saved = self._update(x, du, 1.0); g1, r = self._gres(xn)
        return 1.0, xn, g1, r

    # -------------------------------------------------------------- driver with automatic increment cutting
    def _snap(self):
        rb = {k: {n: v[n].clone() for n in ('c', 'R', 'F', 'M', 'vp', 'ap', 'wp', 'alp', 'hp', 'dhp') if n in v} for k, v in self.rb.items()}
        ps = [{n: (getattr(p, n).clone() if torch.is_tensor(getattr(p, n)) else getattr(p, n))
               for n in ('anchor_tri', 'anchor_L', 'anchor_ok', 'stick', 'cand', 'tie_off', 'tied_done', 'force_n', 'force_t', 'gap', 'lam')} for p in self.passes]
        return self.x.clone(), self.t, rb, ps, (self.vp.clone(), self.ap.clone())

    def _restore(self, S):
        x, t, rb, ps = S[:4]; self.x = x.clone(); self.t = t
        if len(S) > 4: self.vp, self.ap = S[4][0].clone(), S[4][1].clone()
        for k, v in rb.items(): self.rb[k].update({n: w.clone() for n, w in v.items()})
        for p, d in zip(self.passes, ps):
            for n, v in d.items(): setattr(p, n, v.clone() if torch.is_tensor(v) else v)

    def run(self, t_stop=None, on_increment=None, resume=None):
        """FEBio-like auto time stepping: the nominal increments (increments_per_step) are must-points; an increment that
        does not converge is retried from the last converged state with half the size (up to max_cuts halvings, else stop:
        F-0004); after an easy increment the size grows back (x1.5, never above nominal, never across a must-point).
        resume: a state from _snap() (e.g. a checkpoint); increments up to its time are skipped."""
        t = 0.0; hist = []; self.internal_scale = 1.0
        for si, st in enumerate(self.feb['steps']):
            ctl = st['control']; n = ctl['time_steps']; h = ctl['step_size']
            inc = self.o['increments_per_step'] or n
            if self._dyn_params(ctl) is not None: inc = inc * int(self.o['dyn_inc_factor'])   # finer increments in dynamic steps (increment-convergence runs)
            t_end = t + n * h; dt0 = (t_end - t) / inc
            mid = resume is not None and t - 1e-12 < resume[1] < t_end - 1e-12
            if mid:                                                       # state first: the step's references (relative rigid
                self._restore(resume)                                     # prescriptions, ramped forces) are taken at its start
                if resume[1] > t + 1e-12 and any(b.get('relative') or b.get('ramp') for b in st['bcs']):
                    raise NotImplementedError('resume inside a step with relative or ramped rigid boundary conditions')
            self._step_setup(st, t, t_end); self.ctl = ctl; self._step_id = si; self._spd_off = False
            self.dyn = self._dyn_params(ctl)
            self._set_delta()
            if self.dyn is None and (float(self.vp.abs().max()) > 0 or float(self.ap.abs().max()) > 0):
                raise NotImplementedError('a static step after a dynamic step (FEBio keeps extrapolating the velocities)')
            grid = [t + dt0 * k for k in range(1, inc + 1)]; gi = 0; dt = dt0; tc = t
            tp = [float(q) for q in (self.o['time_points'] or []) if t + 1e-9 < float(q) < t_end - 1e-9]
            if tp:                                                        # explicit must-points inside this step (e.g. the
                grid = sorted(tp) + [t_end]; dt0 = t_end - t; dt = dt0    # time points of a reference run): one increment
                                                                          # per interval, cut and regrown as usual
            if resume is not None and resume[1] > t - 1e-12:
                if resume[1] >= t_end - 1e-12: t = t_end; continue
                tc = resume[1]; gi = sum(g_ <= tc + 1e-12 for g_ in grid); resume = None
            while gi < len(grid):
                S = self._snap(); cuts = 0
                while True:
                    tn = min(tc + dt, grid[gi])
                    self.t = tn; self.dt_inc = tn - tc
                    for p in self.passes:
                        if p.kind == 'tied' and not p.tied_done and self.t >= p.init_time - 1e-12:
                            p.tie(self.x); p.tied_done = True
                    self.internal_scale = max(self._force_scale(), 1e-6)
                    info = self.relax(label=f"{st['name']} t={self.t:.4f}")
                    if info['converged']: break
                    if self.o['verbose']: print(f"  [cut] t={tn:.5f} dt {tn - tc:.2e} failed ({info['why']}, {info['iters']} it): retry with half", flush=True)
                    self._restore(S); cuts += 1; dt = (tn - tc) / 2
                    if cuts > self.o['max_cuts']:
                        if self.o['stop_unconverged']:
                            raise RuntimeError(f'Newton not converged at t={tn:.5f} after {cuts - 1} cuts: {info}')
                        break
                info['dt'] = tn - tc; info['cuts'] = cuts
                self._kin_commit()
                tc = tn
                if abs(tc - grid[gi]) < 1e-12: gi += 1
                if info['iters'] <= 6 and cuts == 0: dt = min(dt * 1.5, dt0)
                if tp and cuts == 0: dt = dt0                             # explicit points: go straight to the next one
                row = self.record(); row.update(info, step=st['name']); hist.append(row)
                if self.o['verbose']:
                    print(f"[{st['name']}] t={self.t:.4f} dt {info['dt']:.3g} iters {info['iters']} {info['seconds']:.1f}s "
                          + ' '.join(f"{v['name']}: x {np.round(v['x'], 4).tolist()} th {np.round(v['th'], 5).tolist()} F {np.round(v['F'], 3).tolist()} M {np.round(v['M'], 2).tolist()}"
                                     for v in row['rigid'].values() if v['name'] != 'Fixed'), flush=True)
                if on_increment: on_increment(self, row)
                if t_stop is not None and self.t >= t_stop - 1e-12: return hist
            t = t_end
        return hist

    def _set_delta(self):
        """contact rounding width of the current step. A static step uses the wide value: the rounding is the regularisation
        that lets a weakly held body (the cage on three pin nodes) find its seat between two surfaces; with a width of
        1e-4 mm or less Newton does not converge at the first touch of the production deck (the whole cage moves by the
        limiter length in every iteration; FEBio passes there with line steps near zero and its displacement / energy
        norms only). A dynamic step has inertia as regularisation and uses the narrow value: the law is then FEBio's plain
        penalty for every node that carries load (working penetration 3e-5 mm in the production deck; with the wide
        value every such node stays inside the rounding and an increment needs 30 - 45 iterations against 4 - 10)."""
        d = self.o['contact_delta_dynamic']
        contact.DELTA = float(d) if (self.dyn is not None and d is not None) else self._delta_static

    def _tols(self):
        """FEBio convergence tolerances: opts override, else the step's Control block, else FEBio defaults."""
        ctl = getattr(self, 'ctl', None) or {}
        d = dict(dtol=0.001, etol=0.01, rtol=0.0, lstol=0.9)
        return {k: self.o.get(k) if self.o.get(k) is not None else ctl.get(k, v) for k, v in d.items()}
