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


class NewtonSolver(S.Solver):
    def __init__(self, model, opts=None):
        o = dict(compile=False, compile_contact=True, dtol=None, etol=None, rtol=None, stop_unconverged=True, max_newton=60, refactor_every=None, ls_conv_min=0.1, max_cuts=6, reg=1e-16, res_abs=0.05, line_search='energy', max_du=0.05, ls_min=0.01, ls_iter=5, contact_band=0.05, ls_max=6,
                 matrix='spd', solve_tol=1e-8, halo=24, threads=2, profile=False,
                 quasi=True, max_ups=15, qn_rho=0.6, qn_grow=2.0, qn_cmax=1e5)
        o.update(opts or {}); super().__init__(model, o)
        self._pattern = None; self._ds = None; self._dsP = None; self.tm = {}; self.tn = {}; self._mode = None; self._spd_off = False; self._solvers = {}; self._qn = []; self._fkey = None; self._need_fac = False
        self._mt = _mt_lib(); contact.COMPILE = bool(self.o['compile_contact'])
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
            idx = [i for i in range(6) if allowed[i]]
            if not idx: continue
            cmap = {i: nd + a for a, i in enumerate(idx)}; nd += len(idx); self.rcols[k] = cmap
            nodes = rb['nodes']; r = x[nodes] - rb['c']
            for d in range(3):
                if d in cmap:
                    rows.append(3 * nodes + d); cols.append(torch.full_like(nodes, cmap[d])); vals.append(torch.ones(len(nodes), dtype=DT, device=dev))
            # dx = dtheta x r  ->  dx_d = sum_e eps_{d e f}... written out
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
        V = []
        for g in self.groups:
            prm, extra = self._tangent_params(g)
            V.append(kern.elem_tangent(g.kind, x[g.conn], g.G, g.w, prm, extra).reshape(-1))   # internal force tangent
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
        R, C, V = [], [], []; FL = []
        def add_blocks(nodes, K):                          # nodes (E, n), K (E, n, 3, n, 3)
            r, c = self._blocks(nodes); R.append(r); C.append(c); V.append(K.reshape(-1))
        for p in self.passes:
            psf = 1.0 if p.plc is None else self.lc(p.plc)
            if psf == 0 or (p.kind == 'tied' and (p.tie_off is None or self.t < p.init_time - 1e-12)): continue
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
            else:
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
            if self.o['matrix'] != 'general': Kc = 0.5 * (Kc + Kc.transpose(1, 2))     # the interpolated-normal law is not conservative:
            add_blocks(nodes, Kc.reshape(len(kk), 4, 3, 4, 3))                         # symmetric part only (quasi-Newton absorbs the rest)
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
            H = 0.5 * (A + A.T) - torch.trace(A) * torch.eye(3, dtype=DT, device=self.dev)
            for a in rot:
                for b in rot:
                    R_.append(cmap[a]); C_.append(cmap[b]); V_.append(-H[a - 3, b - 3])
        if not R_: return None
        return csp.coo_matrix((_to_cp(torch.stack(V_)), (cp.asarray(R_), cp.asarray(C_))), shape=(self.nd, self.nd)).tocsr()

    def _nonsym(self):
        """True while a term with a non-symmetric tangent is active (follower pressure)."""
        return any(Pq['scale'] * self.lc(Pq['lc']) != 0 for Pq in self.pressure)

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
            e['ds'].plan(); self.n_plans = getattr(self, 'n_plans', 0) + 1; self._solvers[mode] = e
            self._tick('cuDSS plan', t0)
        self._ds = e['ds']; self._b = e['b']
        t0 = _time.time(); self._ds.factorize(); self._tick('cuDSS factorize', t0)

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
                    tgt = 0.0 if mode[d] == 'fixed' else self.rval[k][d]['scale'] * self.lc(self.rval[k][d]['lc'])
                    rb['c'][i] = rb['com0'][i] + tgt
            if any(mode[d] in ('fixed', 'presc') for d in ROT) and not all(mode[d] in ('fixed', 'presc') for d in ROT):
                pass                                                          # partial rotation fixes are not used in these models
            elif all(mode[d] in ('fixed', 'presc') for d in ROT):
                w = torch.tensor([0.0 if mode[d] == 'fixed' else self.rval[k][d]['scale'] * self.lc(self.rval[k][d]['lc']) for d in ROT],
                                 dtype=DT, device=self.dev)
                rb['R'] = rotvec_to_R(w)

    # -------------------------------------------------------------- one load increment
    def relax(self, label=''):
        o = self.o; t0 = _time.time()
        self._update_fixed_val()
        x = torch.where(self.fixed, self.fixed_val, self.x)
        self._prescribe_rigid(); self._apply_rigid(x)
        for p in self.passes:
            if p.kind != 'tied': p.search(x)
            if p.kind == 'sliding' and p.mu > 0: p.set_anchor(x)
        self._dofmap(x)
        g, r = self._gres(x)
        tol = self._tols()
        nfac = 0; tot = 0; naug = 0; key = (self.nd, getattr(self, '_step_id', 0))
        while True:                                                       # augmented Lagrangian passes (FEBio laugon)
            conv = False; it = 0; U = torch.zeros(self.nd, dtype=DT, device=self.dev); why = 'max_newton'
            while it < o['max_newton']:
                it += 1; tot += 1
                # quasi-Newton (BFGS, as FEBio): the factorisation is kept over iterations and increments; a new one is made
                # when there is none for this dof layout, after max_ups updates, or when the last step contracted poorly
                if self._fkey != key or self._need_fac or len(self._qn) >= o['max_ups'] or not o['quasi']:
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
                a, xn, gnew, r = self._line_search_energy(x, du, g)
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
                ok = ((tol['rtol'] <= 0 or normR1 <= tol['rtol'] * normRi) and (tol['dtol'] <= 0 or normu <= tol['dtol']**2 * normU)
                      and (tol['etol'] <= 0 or normE1 <= tol['etol'] * normEi))
                # a strongly cut line step makes the displacement / energy norms small without equilibrium (FEBio: s < LSmin)
                # absolute floor: total out-of-balance force <= res_abs (0.05) N over the whole model (loads: 1.5 N m moments, joint
                # forces of tens of N); FEBio's relative norms alone stall when an increment starts almost in equilibrium
                if (ok and a >= o['ls_conv_min']) or normR1 <= 1e-24 * max(normRi, 1e-300) or float(g.norm()) <= o['res_abs']:
                    conv = True; break
            if not conv or not self._augment(naug): break
            naug += 1; g, r = self._gres(x)
        self.x = x
        return dict(iters=tot, augmentations=naug, factorizations=nfac, converged=conv, seconds=_time.time() - t0, res=float(g.norm()),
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

    # -------------------------------------------------------------- driver with automatic increment cutting
    def _snap(self):
        rb = {k: {n: v[n].clone() for n in ('c', 'R', 'F', 'M')} for k, v in self.rb.items()}
        ps = [{n: (getattr(p, n).clone() if torch.is_tensor(getattr(p, n)) else getattr(p, n))
               for n in ('anchor_tri', 'anchor_L', 'anchor_ok', 'stick', 'cand', 'tie_off', 'tied_done', 'force_n', 'force_t', 'gap', 'lam')} for p in self.passes]
        return self.x.clone(), self.t, rb, ps

    def _restore(self, S):
        x, t, rb, ps = S; self.x = x.clone(); self.t = t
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
            t_end = t + n * h; dt0 = (t_end - t) / inc
            self._step_setup(st, t, t_end); self.ctl = ctl; self._step_id = si; self._spd_off = False
            grid = [t + dt0 * k for k in range(1, inc + 1)]; gi = 0; dt = dt0; tc = t
            if resume is not None and resume[1] > t - 1e-12:
                if resume[1] >= t_end - 1e-12: t = t_end; continue
                self._restore(resume); tc = resume[1]; gi = sum(g_ <= tc + 1e-12 for g_ in grid)
            while gi < len(grid):
                S = self._snap(); cuts = 0
                while True:
                    tn = min(tc + dt, grid[gi])
                    self.t = tn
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
                tc = tn
                if abs(tc - grid[gi]) < 1e-12: gi += 1
                if info['iters'] <= 6 and cuts == 0: dt = min(dt * 1.5, dt0)
                row = self.record(); row.update(info, step=st['name']); hist.append(row)
                if self.o['verbose']:
                    print(f"[{st['name']}] t={self.t:.4f} dt {info['dt']:.3g} iters {info['iters']} {info['seconds']:.1f}s "
                          + ' '.join(f"{v['name']}: x {np.round(v['x'], 4).tolist()} th {np.round(v['th'], 5).tolist()} F {np.round(v['F'], 3).tolist()} M {np.round(v['M'], 2).tolist()}"
                                     for v in row['rigid'].values() if v['name'] != 'Fixed'), flush=True)
                if on_increment: on_increment(self, row)
                if t_stop is not None and self.t >= t_stop - 1e-12: return hist
            t = t_end
        return hist

    def _tols(self):
        """FEBio convergence tolerances: opts override, else the step's Control block, else FEBio defaults."""
        ctl = getattr(self, 'ctl', None) or {}
        d = dict(dtol=0.001, etol=0.01, rtol=0.0, lstol=0.9)
        return {k: self.o.get(k) if self.o.get(k) is not None else ctl.get(k, v) for k, v in d.items()}
