"""Node-to-facet penalty contact (explicit / dynamic relaxation), following FEBio's sliding-elastic and tied-elastic logic.

Slave side: nodes with tributary areas (facet area / n per node). Master side: triangles (quads split in two).
Penalty (FEBio auto_penalty, FEContactInterface::AutoPenalty): eps = penalty * E_n * A / V of the facet's own element
(N / mm^3, traction = eps * gap); per slave node eps from its facets (area-weighted), force = eps * A_node * gap.
sliding (frictionless or Coulomb friction, FESlidingElasticInterface::ContactTraction):
  stick trial with the anchor = master point under the slave node at the start of the load increment:
     t = eps * (x_anchor - x_slave);  stick if t_n < 0 (compressive) and |t_t| < mu |t_n|
  else slip: p_n = max(eps * g, 0), t = p_n * n_master + mu * p_n * (direction of the tangential part of x_anchor - x_slave)
tied (FETiedElasticInterface): x_slave is held to its master point (fixed barycentric coordinates) at the tie time, offset kept.
two_pass: the same with the roles swapped, both passes added (as FEBio).

Contact direction and gap (2026-12-13): the direction n is the vertex normal field of the master surface (area-weighted
vertex normals, interpolated with the barycentrics of the closest point, normalised), the gap is g = (q - x_slave) . n and
the force fades with the tangential offset of the slave from its closest point over a length l0 (a node beside the boundary
edge of the master surface). Reasons: with the old direction (q - x_slave) / |q - x_slave| a node held at zero gap by an
augmented-Lagrangian multiplier had an undefined direction on a facet edge (force jump of the size of the multiplier,
tied p062 stalled at t 9.035); the facet normal jumps across interior edges. The normal force k * smooth(g + lam / k) is the
same in stick and slip; the Coulomb test acts on the tangential part of the stick trial only (plan item V5b).
"""
import numpy as np, torch
from mech import DT


def tri_faces(faces):
    out = []
    for f in faces:
        if len(f) == 3: out.append(f)
        elif len(f) == 4: out.append(f[[0, 1, 2]]); out.append(f[[0, 2, 3]])
        else: raise NotImplementedError('facet with %d nodes' % len(f))
    return np.array(out)


def node_areas(faces, X):
    nodes = np.unique(np.concatenate(faces)); idx = {n: k for k, n in enumerate(nodes)}; A = np.zeros(len(nodes))
    fa = []
    for f in faces:
        P = X[f]
        a = 0.5 * np.linalg.norm(np.cross(P[1] - P[0], P[2] - P[0])) if len(f) == 3 else \
            0.5 * np.linalg.norm(np.cross(P[2] - P[0], P[3] - P[1]))
        fa.append(a)
        for n in f: A[idx[n]] += a / len(f)
    return nodes, A, np.array(fa)


def closest_on_tris(p, a, b, c):
    """Closest point on triangles (Ericson, Real-Time Collision Detection 5.1.5), batched. Returns barycentrics (.., 3)."""
    ab, ac, ap = b - a, c - a, p - a
    d1, d2 = (ab * ap).sum(-1), (ac * ap).sum(-1)
    bp = p - b; d3, d4 = (ab * bp).sum(-1), (ac * bp).sum(-1)
    cp = p - c; d5, d6 = (ab * cp).sum(-1), (ac * cp).sum(-1)
    va = d3 * d6 - d5 * d4; vb = d5 * d2 - d1 * d6; vc = d1 * d4 - d3 * d2
    den = va + vb + vc
    den = torch.where(den.abs() < 1e-30, torch.full_like(den, 1e-30), den)
    v = vb / den; w = vc / den; u = 1 - v - w                             # interior
    L = torch.stack([u, v, w], -1)
    def setw(mask, val):
        nonlocal L
        L = torch.where(mask[..., None], val, L)
    one, zero = torch.ones_like(d1), torch.zeros_like(d1)
    # edge regions
    m_ab = (vc <= 0) & (d1 >= 0) & (d3 <= 0); t_ab = d1 / torch.where((d1 - d3).abs() < 1e-30, one, d1 - d3)
    setw(m_ab, torch.stack([1 - t_ab, t_ab, zero], -1))
    m_ac = (vb <= 0) & (d2 >= 0) & (d6 <= 0); t_ac = d2 / torch.where((d2 - d6).abs() < 1e-30, one, d2 - d6)
    setw(m_ac, torch.stack([1 - t_ac, zero, t_ac], -1))
    m_bc = (va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0)
    den_bc = (d4 - d3) + (d5 - d6); t_bc = (d4 - d3) / torch.where(den_bc.abs() < 1e-30, one, den_bc)
    setw(m_bc, torch.stack([zero, 1 - t_bc, t_bc], -1))
    # vertex regions
    setw((d1 <= 0) & (d2 <= 0), torch.stack([one, zero, zero], -1))
    setw((d3 >= 0) & (d4 <= d3), torch.stack([zero, one, zero], -1))
    setw((d6 >= 0) & (d5 <= d6), torch.stack([zero, zero, one], -1))
    return L


def facet_points(faces, X):
    """integration points of the slave facets where FEBio places them (FESurface: quad4 -> 2 x 2 Gauss, tri3 -> one point).
    -> node ids (n, 4) (tri3: the third node twice, its second copy with weight 0), shape function values (n, 4), their
    derivatives along the two surface coordinates (n, 4) each, Gauss weight (n,), facet index (n,). The area of a point is
    weight * |g0 x g1| with the base vectors g0 = sum dNr x, g1 = sum dNs x."""
    a = 1.0 / np.sqrt(3.0); SN, SW, DR, DS, GW, FI = [], [], [], [], [], []
    for fi, fc in enumerate(faces):
        if len(fc) == 4:
            for r, t in ((-a, -a), (a, -a), (a, a), (-a, a)):
                SN.append(list(fc)); SW.append([0.25 * (1 - r) * (1 - t), 0.25 * (1 + r) * (1 - t), 0.25 * (1 + r) * (1 + t), 0.25 * (1 - r) * (1 + t)])
                DR.append([-0.25 * (1 - t), 0.25 * (1 - t), 0.25 * (1 + t), -0.25 * (1 + t)]); DS.append([-0.25 * (1 - r), -0.25 * (1 + r), 0.25 * (1 + r), 0.25 * (1 - r)])
                GW.append(1.0); FI.append(fi)
        elif len(fc) == 3:
            SN.append([fc[0], fc[1], fc[2], fc[2]]); SW.append([1 / 3, 1 / 3, 1 / 3, 0.0]); DR.append([-1.0, 1.0, 0.0, 0.0]); DS.append([-1.0, 0.0, 1.0, 0.0])
            GW.append(0.5); FI.append(fi)
        else: raise NotImplementedError('contact facet with %d nodes' % len(fc))
    return np.array(SN), np.array(SW), np.array(DR), np.array(DS), np.array(GW), np.array(FI)


class Pass:
    """one slave-node / master-triangle pass. With points=True the slave side is the set of facet integration points
    (facet_points; penalty of the point's own facet, area of the current facet), as FEBio's sliding-elastic and tied-elastic
    interfaces do; the per-point arrays (anchor, gap, forces, multiplier) then have one row per integration point, and s
    stays the list of slave nodes."""
    def __init__(self, slave_faces, master_faces, X, eps_node, dev, kind, mu=0.0, search_radius=1.0, k_cand=8, eps_face=None, points=False, slave_normal=False):
        self.kind = kind; self.mu = mu; self.R = search_radius; self.K = k_cand
        self.sn = bool(slave_normal)                                  # contact direction = normal of the slave facet at the point (points only)
        if self.sn and not points: raise ValueError('contact_normal="slave" needs contact_points="gauss"')
        if self.sn and kind != 'tied' and mu > 0: raise NotImplementedError('friction with contact_normal="slave"')
        self.fric = mu > 0                                            # friction branch on / off; mu itself may follow a load curve
        nodes, A, _ = node_areas(slave_faces, X)
        self.s = torch.tensor(nodes, device=dev); self.A = torch.tensor(A, dtype=DT, device=dev)
        self.k = torch.tensor(eps_node(nodes) * A, dtype=DT, device=dev)          # N / mm per node
        self.pt = bool(points)
        if self.pt:
            SN, SW, DR, DS, GW, FI = facet_points(slave_faces, X)
            self.k_mass = self.k                                      # per slave node (mass scaling of the relaxation solver)
            self.SN = torch.tensor(SN, device=dev); self.SW, self.DR, self.DS, self.GW = (torch.tensor(v, dtype=DT, device=dev) for v in (SW, DR, DS, GW))
            self.eps = torch.tensor(np.asarray(eps_face, dtype=float)[FI], dtype=DT, device=dev)            # N / mm^3 per point
            self.k = self.eps * pt_geom(torch.tensor(X, dtype=DT, device=dev)[self.SN], self.SW, self.DR, self.DS, self.GW)[1]   # reference N / mm per point
            nodes = SN                                                # the per-point arrays below: one row per point
        self.tri = torch.tensor(tri_faces(master_faces), device=dev)
        tr = self.tri.cpu().numpy(); ed = np.concatenate([np.linalg.norm(X[tr[:, i]] - X[tr[:, (i + 1) % 3]], axis=1) for i in range(3)])
        self.l0 = 0.2 * float(np.median(ed))                         # fade length beside the boundary of the master surface
        n = len(nodes)
        self.cand = None
        self.anchor_tri = torch.zeros(n, 3, dtype=torch.long, device=dev); self.anchor_L = torch.zeros(n, 3, dtype=DT, device=dev)
        self.anchor_ok = torch.zeros(n, dtype=torch.bool, device=dev)
        self.rmap = False; self.psf_last = 1.0                        # anchor rule of a node that slipped (set_anchor); penalty scale of the last force call
        self.rmap_law = False                                         # option friction_anchor='return_map_law' (set_anchor)
        self.tie_off = None
        self.lam = torch.zeros(n, dtype=DT, device=dev)                # augmented Lagrangian multiplier per slave node (N)
        self.force_n = torch.zeros(n, dtype=DT, device=dev); self.force_t = torch.zeros(n, 3, dtype=DT, device=dev)
        self.stick = torch.zeros(n, dtype=torch.bool, device=dev); self.gap = torch.zeros(n, dtype=DT, device=dev)
        self._fn = None

    def pos(self, x):
        """positions of the slave points: the slave nodes, or the facet integration points (points=True)."""
        return (self.SW[:, :, None] * x[self.SN]).sum(1) if self.pt else x[self.s]

    def search(self, x):
        """candidate master triangles: the K nearest centroids of each slave node (brute force in chunks)."""
        cen = x[self.tri].mean(1); ps = self.pos(x); out = []
        for s0 in range(0, len(ps), 4096):
            d = torch.cdist(ps[s0:s0 + 4096], cen)
            out.append(torch.topk(d, min(self.K, cen.shape[0]), largest=False).indices)
        self.cand = torch.cat(out)

    def project(self, x):
        if self.cand is None: self.search(x)
        ps = self.pos(x); T = self.tri[self.cand]                 # (n, K, 3)
        a, b, c = x[T[..., 0]], x[T[..., 1]], x[T[..., 2]]
        L = closest_on_tris(ps[:, None], a, b, c)
        q = L[..., 0:1] * a + L[..., 1:2] * b + L[..., 2:3] * c
        d = (ps[:, None] - q).norm(dim=-1)
        k = d.argmin(1); ar = torch.arange(len(ps), device=x.device)
        tri = T[ar, k]; Lk = L[ar, k]
        A_, B_, C_ = a[ar, k], b[ar, k], c[ar, k]
        nrm = torch.cross(B_ - A_, C_ - A_, dim=-1); nrm = nrm / nrm.norm(dim=-1, keepdim=True).clamp_min(1e-30)
        return tri, Lk, q[ar, k], nrm, d[ar, k]

    def vertex_normals(self, x):
        """unit area-weighted vertex normals of the master surface, (N, 3) (zero rows for other nodes)."""
        return vertex_normals(x, self.tri)

    def set_anchor(self, x):
        """start of a load increment: Coulomb friction with stick memory (F-0003). A node that ended the last increment in
        stick keeps its stick point; a node that slipped, or was not in contact, is re-anchored at its current projection.
        NOTE (verifier round 2, checked in the source): this is NOT what FEBio 4 does. FESlidingElasticInterface::Update
        re-projects (ProjectSurface, sets m_rs) before InitSlidingSurface (m_rsp = m_rs) at iteration 0 of every
        increment, so FEBio forgets the stick point each increment and creeps under sustained / cyclic shear. Here the
        physically correct rule is used; FEBio is therefore not the reference for sustained or cyclic friction."""
        tri, L, q, nrm, d = self.project(x)
        keep = self.stick & self.anchor_ok
        if self.rmap and not self.pt:
            # option friction_anchor='return_map' (plan item V12; return mapping, Wriggers 2006): a node that slipped keeps the
            # elastic stretch of the friction limit. Its anchor is put at the point of its master triangle whose tangential
            # offset from the node is ft / k (ft = tangential part of its converged force), so the stick trial of the next
            # increment starts on the friction limit and not at zero. With the default rule (re-anchor at the projection) the
            # node drops its tangential force at every increment start, the load moves to its neighbours and a block held
            # near the limit creeps with the number of increments.
            fs = self.force_t; fn = (fs * nrm).sum(-1, keepdim=True); ft = fs - fn * nrm; ps = self.pos(x)
            slipped = self.anchor_ok & ~self.stick & (self.force_n > 0) & (d < self.R)
            dq = q - ps; A = q - (dq - (dq * nrm).sum(-1, keepdim=True) * nrm) + ft / (self.k * self.psf_last).clamp_min(1e-300)[:, None]
            a, b, c = x[tri[:, 0]], x[tri[:, 1]], x[tri[:, 2]]; v0, v1, v2 = b - a, c - a, A - a
            d00, d01, d11, d20, d21 = (v0 * v0).sum(-1), (v0 * v1).sum(-1), (v1 * v1).sum(-1), (v2 * v0).sum(-1), (v2 * v1).sum(-1)
            den = (d00 * d11 - d01 * d01).clamp_min(1e-300); v = (d11 * d20 - d01 * d21) / den; w = (d00 * d21 - d01 * d20) / den
            L = torch.where(slipped[:, None], torch.stack([1 - v - w, v, w], 1), L)
        if self.rmap_law and not self.pt:
            # option friction_anchor='return_map_law' (plan item V6, found 2026-12-23): the return mapping with the normal of
            # the FORCE LAW. sliding_fn splits the contact force with the interpolated vertex normal n at the closest point;
            # the two rules above use the facet normal nrm. On a curved master surface the two differ (design p014, two
            # contact surfaces: median 1.3 to 1.5 deg, largest 7.3 to 9.0 deg on nodes in contact), and an anchor placed with the facet normal gives a stick
            # trial of k x (part of the closest-point vector tangential to n) instead of the stored force: in a static
            # step (rounding 0.005 mm, gaps about 2e-3 mm) that is above the friction limit for 90 to 94 % of the nodes in
            # contact (7 to 8 times for the median node), which slip at once in a direction set by geometry, each increment starts with a residual that does not
            # shrink with the increment size, and Newton can run into a repeating pattern that no cut removes.
            # Here a node that slipped keeps the stretch ft / k with ft = the part of its stored force tangential to n,
            # and every re-anchored node is put on the plane of its closest facet ALONG n: a node without a stored
            # stretch starts with a zero tangential trial, a node that slipped starts exactly on its stored force.
            # On a flat master (n = nrm) the anchor of a node that slipped is the one of 'return_map'; other re-anchored
            # nodes get the point of the facet PLANE and not the clamped closest point (they differ at the edge of the
            # master). Development check on the V12 and V16 decks (v12b_law_flat.py, v16b_law_flat.py): the answers
            # differ from 'return_map' by at most 4.2e-4 mm and 0.4 % of mu.
            vn = vertex_normals(x, self.tri); ps = self.pos(x)
            g, n, W = gap_normal(ps, q, L, vn[tri[:, 0]], vn[tri[:, 1]], vn[tri[:, 2]], self.l0)
            fs = self.force_t; ft = fs - (fs * n).sum(-1, keepdim=True) * n
            slipped = self.anchor_ok & ~self.stick & (self.force_n > 0) & (d < self.R)
            tau = torch.where(slipped[:, None], ft / (self.k * self.psf_last).clamp_min(1e-300)[:, None], torch.zeros_like(ft))
            a, b, c = x[tri[:, 0]], x[tri[:, 1]], x[tri[:, 2]]
            y = ps + tau; al = -((y - a) * nrm).sum(-1) / (n * nrm).sum(-1).clamp_min(1e-12)
            v0, v1, v2 = b - a, c - a, y + al[:, None] * n - a
            d00, d01, d11, d20, d21 = (v0 * v0).sum(-1), (v0 * v1).sum(-1), (v1 * v1).sum(-1), (v2 * v0).sum(-1), (v2 * v1).sum(-1)
            den = (d00 * d11 - d01 * d01).clamp_min(1e-300); v = (d11 * d20 - d01 * d21) / den; w = (d00 * d21 - d01 * d20) / den
            L = torch.stack([1 - v - w, v, w], 1)
        self.anchor_tri = torch.where(keep[:, None], self.anchor_tri, tri)
        self.anchor_L = torch.where(keep[:, None], self.anchor_L, L)
        self.anchor_ok = keep | (d < self.R)

    def tie(self, x):
        self.search(x)
        tri, L, q, nrm, d = self.project(x)
        self.anchor_tri, self.anchor_L = tri, L
        self.tie_off = self.pos(x) - q
        self.anchor_ok = d < self.R

    def forces(self, x, f, psf=1.0):
        """adds contact forces to f (N, 3) in place; master nodes get the reaction through the barycentrics."""
        if psf == 0 or (self.kind == 'tied' and self.tie_off is None): self.force_n.zero_(); self.force_t.zero_(); return
        if self.cand is None: self.search(x)
        if self.pt:
            if self._fn is None:
                fn = tied_fn_pt if self.kind == 'tied' else (sliding_fn_ptn if self.sn else sliding_fn_pt)
                self._fn = torch.compile(fn, dynamic=False) if COMPILE else fn
            G = (self.SN, self.SW, self.DR, self.DS, self.GW, self.eps * psf)
            if self.kind == 'tied':
                fa, fs = self._fn(x, *G, self.anchor_tri, self.anchor_L, self.tie_off, self.anchor_ok, x.shape[0]); self.force_t = fs
            else:
                mu = torch.as_tensor(self.mu, dtype=DT, device=x.device)
                fa, fs, fn_, stick, g = self._fn(x, *G, self.tri[self.cand], self.R, mu, self.anchor_tri, self.anchor_L, self.anchor_ok, x.shape[0],
                                                 self.lam * psf, self.tri, self.l0, self.fric)
                self.force_t, self.force_n, self.stick, self.gap = fs, fn_, stick, g
            f += fa; return
        if self._fn is None:
            fn = tied_fn if self.kind == 'tied' else sliding_fn
            self._fn = torch.compile(fn, dynamic=False) if COMPILE else fn
        k = self.k * psf; self.psf_last = float(psf)
        if self.kind == 'tied':
            fa, fs = self._fn(x, self.s, self.anchor_tri, self.anchor_L, self.tie_off, self.anchor_ok, k, x.shape[0])
            self.force_t = fs
        else:
            mu = torch.as_tensor(self.mu, dtype=DT, device=x.device)     # a tensor: a changing value must not recompile the function
            fa, fs, fn_, stick, g = self._fn(x, self.s, self.tri[self.cand], k, self.R, mu, self.anchor_tri, self.anchor_L,
                                             self.anchor_ok, x.shape[0], self.lam * psf, self.tri, self.l0, self.fric)
            self.force_t, self.force_n, self.stick, self.gap = fs, fn_, stick, g
        f += fa


COMPILE = True


def _project(ps, T, x):
    a, b, c = x[T[..., 0]], x[T[..., 1]], x[T[..., 2]]
    L = closest_on_tris(ps[:, None], a, b, c)
    q = L[..., 0:1] * a + L[..., 1:2] * b + L[..., 2:3] * c
    d = ((ps[:, None] - q)**2).sum(-1)
    k = d.argmin(1); ar = torch.arange(ps.shape[0], device=x.device)
    A_, B_, C_ = a[ar, k], b[ar, k], c[ar, k]
    nrm = torch.cross(B_ - A_, C_ - A_, dim=-1); nrm = nrm / nrm.norm(dim=-1, keepdim=True).clamp_min(1e-30)
    return T[ar, k], L[ar, k], q[ar, k], nrm, torch.sqrt(d[ar, k])


DELTA = 0.005          # mm: the penalty kink at first touch is rounded over this gap (C1 contact force). NOT a neutral value:
                       # the rounding changes the law for every node whose penetration is below DELTA / 2. In the production
                       # cage deck the working penetration is 3e-5 mm (force per node / penalty per node), so with 0.005 every
                       # contact node stays inside the rounding (normal stiffness 10 x below the penalty, gap -2e-3 mm).
                       # newton.NewtonSolver keeps this value in static steps (regularisation of the first touch) and
                       # uses 1e-5 in dynamic steps (options contact_delta, contact_delta_dynamic; NewtonSolver._set_delta).


def smooth_pos(z, d=None):
    """C1 ramp centred on the kink: 0 for z <= -d / 2, (z + d / 2)^2 / (2 d) for |z| < d / 2, z beyond. For a penetration
    above d / 2 the force is exactly the plain penalty k z (as FEBio); the rounding acts only within d / 2 of first touch
    (largest difference k d / 8 at z = 0). Before 2026-12-13 the ramp started at z = 0 and the force was k d / 2 too low
    for every node in contact (block test: normal force 10 % below FEBio). d = None reads the module value DELTA at call
    time (solver option contact_delta)."""
    if d is None: d = DELTA
    zc = (z + 0.5 * d).clamp_min(0.0)
    return torch.where(zc < d, zc * zc / (2 * d), zc - d / 2)


def vertex_normals(x, tri_all):
    a, b, c = x[tri_all[:, 0]], x[tri_all[:, 1]], x[tri_all[:, 2]]
    cr = torch.cross(b - a, c - a, dim=-1)
    vn = torch.zeros_like(x)
    vn.index_add_(0, tri_all[:, 0], cr); vn.index_add_(0, tri_all[:, 1], cr); vn.index_add_(0, tri_all[:, 2], cr)
    return vn / vn.norm(dim=-1, keepdim=True).clamp_min(1e-30)


def gap_normal(ps, q, L, nA, nB, nC, l0: float):
    """contact direction n (interpolated unit vertex normals at the closest point q, barycentrics L), signed gap
    g = (q - ps) . n (> 0: the slave is behind the master surface) and the fade factor W in [0, 1]: 1 while the tangential
    offset of the slave from q is zero (closest point inside the surface), smooth to 0 at an offset l0 (slave beside the
    boundary edge; FEBio's ray projection finds no facet there)."""
    n = L[:, 0:1] * nA + L[:, 1:2] * nB + L[:, 2:3] * nC
    n = n / n.norm(dim=-1, keepdim=True).clamp_min(1e-30)
    dv = q - ps; g = (dv * n).sum(-1)
    lt = (dv - g[:, None] * n).norm(dim=-1)
    u = (1.0 - lt / l0).clamp(0.0, 1.0); W = u * u * (3 - 2 * u)
    return g, n, W


def sliding_fn(x, s, T, k, R: float, mu, anchor_tri, anchor_L, anchor_ok, N: int, lam, tri_all, l0: float, fric: bool):
    ps = x[s]
    tri, L, q, nf, d = _project(ps, T, x)
    vn = vertex_normals(x, tri_all)
    g, nrm, W = gap_normal(ps, q, L, vn[tri[:, 0]], vn[tri[:, 1]], vn[tri[:, 2]], l0)   # g > 0: penetration
    g = torch.where(d < R, g, torch.full_like(g, -1.0))
    pn = k * smooth_pos(g + lam / k) * W                     # lam: augmented Lagrangian multiplier (FEBio laugon)
    if fric:
        xa = (anchor_L[:, :, None] * x[anchor_tri]).sum(1)
        dg = xa - ps                                          # anchor - slave
        tt = k[:, None] * (dg - (dg * nrm).sum(-1, keepdim=True) * nrm)       # tangential stick trial on the slave
        tn = tt.norm(dim=-1)
        stick = anchor_ok & (pn > 0) & (tn <= mu * pn)
        slip = (mu * pn / tn.clamp_min(1e-30))[:, None] * tt
        ft = torch.where(stick[:, None], tt, torch.where((anchor_ok & (pn > 0))[:, None], slip, torch.zeros_like(tt)))
        fs = pn[:, None] * nrm + ft
    else:
        stick = torch.zeros_like(g, dtype=torch.bool)
        fs = pn[:, None] * nrm
    f = torch.zeros(N, 3, dtype=x.dtype, device=x.device)
    f.index_add_(0, s, fs)
    f.index_add_(0, tri.reshape(-1), (-L[:, :, None] * fs[:, None, :]).reshape(-1, 3))
    return f, fs, (fs * nrm).sum(-1), stick, g


def pair_forces(xe, k, R, lam, nA, nB, nC, l0):
    """frictionless node-to-triangle penalty force of one slave node on its chosen master triangle, same formula as
    sliding_fn; xe (n, 4, 3) = slave, a, b, c; the vertex normals nA, nB, nC are data (their change with the neighbouring
    facets is left out of the tangent). Returns nodal forces (n, 4, 3). Used for the (autodiff) tangent."""
    ps, a, b, c = xe[:, 0], xe[:, 1], xe[:, 2], xe[:, 3]
    L = closest_on_tris(ps[:, None], a[:, None], b[:, None], c[:, None])[:, 0]
    q = L[:, 0:1] * a + L[:, 1:2] * b + L[:, 2:3] * c
    n = L[:, 0:1] * nA + L[:, 1:2] * nB + L[:, 2:3] * nC
    n = n / n.norm(dim=-1, keepdim=True).clamp_min(1e-30)
    dv = q - ps; g = (dv * n).sum(-1)
    lt = (dv - g[:, None] * n + 1e-300).norm(dim=-1)
    u = (1.0 - lt / l0).clamp(0.0, 1.0); W = u * u * (3 - 2 * u)
    g = torch.where(dv.norm(dim=-1) < R, g, torch.full_like(g, -1.0))
    fs = (k * smooth_pos(g + lam / k) * W)[:, None] * n
    return torch.cat([fs[:, None], -L[:, :, None] * fs[:, None, :]], 1)


def pair_forces_fric(xe, k, R, lam, nA, nB, nC, l0, mu, aL, aok):
    """node-to-triangle force with Coulomb friction of one slave node, same formula as sliding_fn; xe (n, 7, 3) = slave,
    the chosen master triangle a, b, c, the anchor triangle (stick point = aL . anchor nodes). Returns nodal forces
    (n, 7, 3); the anchor nodes carry no force (the reaction goes to a, b, c), they enter through the stick point only.
    Used for the consistent (non-symmetric) tangent by forward-mode autodiff: the branch taken (stick / slip / open) is
    the one of the residual."""
    ps, a, b, c = xe[:, 0], xe[:, 1], xe[:, 2], xe[:, 3]
    L = closest_on_tris(ps[:, None], a[:, None], b[:, None], c[:, None])[:, 0]
    q = L[:, 0:1] * a + L[:, 1:2] * b + L[:, 2:3] * c
    n = L[:, 0:1] * nA + L[:, 1:2] * nB + L[:, 2:3] * nC
    n = n / n.norm(dim=-1, keepdim=True).clamp_min(1e-30)
    dv = q - ps; g = (dv * n).sum(-1)
    lt = (dv - g[:, None] * n + 1e-300).norm(dim=-1)
    u = (1.0 - lt / l0).clamp(0.0, 1.0); W = u * u * (3 - 2 * u)
    g = torch.where(dv.norm(dim=-1) < R, g, torch.full_like(g, -1.0))
    pn = k * smooth_pos(g + lam / k) * W
    dg = (aL[:, :, None] * xe[:, 4:7]).sum(1) - ps
    tt = k[:, None] * (dg - (dg * n).sum(-1, keepdim=True) * n)
    tn = torch.sqrt((tt * tt).sum(-1) + 1e-300)
    act = aok & (pn > 0); stick = act & (tn <= mu * pn)
    slip = (mu * pn / tn)[:, None] * tt
    fs = pn[:, None] * n + torch.where(stick[:, None], tt, torch.where(act[:, None], slip, torch.zeros_like(tt)))
    return torch.cat([fs[:, None], -L[:, :, None] * fs[:, None, :], torch.zeros_like(xe[:, 4:7])], 1)


def tied_fn(x, s, anchor_tri, anchor_L, tie_off, ok, k, N: int):
    ps = x[s]
    q = (anchor_L[:, :, None] * x[anchor_tri]).sum(1)
    fs = -k[:, None] * (ps - q - tie_off) * ok[:, None]
    f = torch.zeros(N, 3, dtype=x.dtype, device=x.device)
    f.index_add_(0, s, fs)
    f.index_add_(0, anchor_tri.reshape(-1), (-anchor_L[:, :, None] * fs[:, None, :]).reshape(-1, 3))
    return f, fs


# ---------------------------------------------------------------------------------------------------------------------
# slave side at the facet integration points (Pass with points=True). Same contact direction, gap, fade and friction law
# as above; the slave position is interpolated from the facet nodes, the stiffness is the penalty of the facet times the
# current area of the point (FEBio integrates over the current surface), and the force goes to the facet nodes with the
# shape function values.
def pt_geom(xs, SW, DR, DS, GW):
    """xs (n, 4, 3) facet nodes -> position (n, 3) and current area (n,) of each integration point."""
    ps = (SW[:, :, None] * xs).sum(1)
    g0 = (DR[:, :, None] * xs).sum(1); g1 = (DS[:, :, None] * xs).sum(1)
    return ps, GW * torch.sqrt((torch.cross(g0, g1, dim=-1) ** 2).sum(-1) + 1e-300)


def sliding_fn_pt(x, SN, SW, DR, DS, GW, eps, T, R: float, mu, anchor_tri, anchor_L, anchor_ok, N: int, lam, tri_all, l0: float, fric: bool):
    ps, dA = pt_geom(x[SN], SW, DR, DS, GW); k = eps * dA
    tri, L, q, nf, d = _project(ps, T, x)
    vn = vertex_normals(x, tri_all)
    g, nrm, W = gap_normal(ps, q, L, vn[tri[:, 0]], vn[tri[:, 1]], vn[tri[:, 2]], l0)
    g = torch.where(d < R, g, torch.full_like(g, -1.0))
    pn = k * smooth_pos(g + lam / k) * W
    if fric:
        xa = (anchor_L[:, :, None] * x[anchor_tri]).sum(1)
        dg = xa - ps
        tt = k[:, None] * (dg - (dg * nrm).sum(-1, keepdim=True) * nrm)
        tn = tt.norm(dim=-1)
        stick = anchor_ok & (pn > 0) & (tn <= mu * pn)
        slip = (mu * pn / tn.clamp_min(1e-30))[:, None] * tt
        ft = torch.where(stick[:, None], tt, torch.where((anchor_ok & (pn > 0))[:, None], slip, torch.zeros_like(tt)))
        fs = pn[:, None] * nrm + ft
    else:
        stick = torch.zeros_like(g, dtype=torch.bool)
        fs = pn[:, None] * nrm
    f = torch.zeros(N, 3, dtype=x.dtype, device=x.device)
    f.index_add_(0, SN.reshape(-1), (SW[:, :, None] * fs[:, None, :]).reshape(-1, 3))
    f.index_add_(0, tri.reshape(-1), (-L[:, :, None] * fs[:, None, :]).reshape(-1, 3))
    return f, fs, (fs * nrm).sum(-1), stick, g


def tied_fn_pt(x, SN, SW, DR, DS, GW, eps, anchor_tri, anchor_L, tie_off, ok, N: int):
    ps, dA = pt_geom(x[SN], SW, DR, DS, GW)
    q = (anchor_L[:, :, None] * x[anchor_tri]).sum(1)
    fs = -(eps * dA)[:, None] * (ps - q - tie_off) * ok[:, None]
    f = torch.zeros(N, 3, dtype=x.dtype, device=x.device)
    f.index_add_(0, SN.reshape(-1), (SW[:, :, None] * fs[:, None, :]).reshape(-1, 3))
    f.index_add_(0, anchor_tri.reshape(-1), (-anchor_L[:, :, None] * fs[:, None, :]).reshape(-1, 3))
    return f, fs


def pair_forces_pt(xe, SW, DR, DS, GW, eps, R, lam, nA, nB, nC, l0):
    """frictionless force of one integration point on its chosen master triangle, same formula as sliding_fn_pt; xe (n, 7, 3)
    = the four facet nodes, a, b, c. Returns nodal forces (n, 7, 3). Used for the (autodiff) tangent."""
    ps, dA = pt_geom(xe[:, 0:4], SW, DR, DS, GW); k = eps * dA; a, b, c = xe[:, 4], xe[:, 5], xe[:, 6]
    L = closest_on_tris(ps[:, None], a[:, None], b[:, None], c[:, None])[:, 0]
    q = L[:, 0:1] * a + L[:, 1:2] * b + L[:, 2:3] * c
    n = L[:, 0:1] * nA + L[:, 1:2] * nB + L[:, 2:3] * nC
    n = n / n.norm(dim=-1, keepdim=True).clamp_min(1e-30)
    dv = q - ps; g = (dv * n).sum(-1)
    lt = (dv - g[:, None] * n + 1e-300).norm(dim=-1)
    u = (1.0 - lt / l0).clamp(0.0, 1.0); W = u * u * (3 - 2 * u)
    g = torch.where(dv.norm(dim=-1) < R, g, torch.full_like(g, -1.0))
    fs = (k * smooth_pos(g + lam / k) * W)[:, None] * n
    return torch.cat([SW[:, :, None] * fs[:, None, :], -L[:, :, None] * fs[:, None, :]], 1)


def pair_tied_pt(xe, SW, DR, DS, GW, eps, L, off, ok):
    """tied force of one integration point, same formula as tied_fn_pt; xe (n, 7, 3) = the four facet nodes and the anchor
    triangle. Returns nodal forces (n, 7, 3). Used for the (autodiff) tangent."""
    ps, dA = pt_geom(xe[:, 0:4], SW, DR, DS, GW)
    q = (L[:, :, None] * xe[:, 4:7]).sum(1)
    fs = -(eps * dA)[:, None] * (ps - q - off) * ok[:, None]
    return torch.cat([SW[:, :, None] * fs[:, None, :], -L[:, :, None] * fs[:, None, :]], 1)


# ---------------------------------------------------------------------------------------------------------------------
# integration points with the contact direction of the slave facet (Pass with points=True, slave_normal=True): FEBio's
# sliding-elastic geometry. The direction is the unit normal nu of the slave facet at the point (current positions,
# towards the master); the point is projected along nu onto the plane of its closest master triangle; the gap is
# g = nu . (ps - q) (> 0: penetration); the force -p nu acts on the point and +p nu on the master at q. The two forces
# are on one line, so the pair has no moment. Frictionless only.
def pt_geom_n(xs, SW, DR, DS, GW):
    """xs (n, 4, 3) facet nodes -> position (n, 3), current area (n,) and unit facet normal (n, 3) of each point."""
    ps = (SW[:, :, None] * xs).sum(1)
    g0 = (DR[:, :, None] * xs).sum(1); g1 = (DS[:, :, None] * xs).sum(1)
    cr = torch.cross(g0, g1, dim=-1); nn = torch.sqrt((cr ** 2).sum(-1) + 1e-300)
    return ps, GW * nn, cr / nn[:, None]


def slave_ray(ps, nu, a, b, c, qc, l0: float):
    """gap g along nu to the plane of the triangle a, b, c, barycentrics L of the hit q = ps - g nu (not clamped), fade W
    from the closest point qc (as gap_normal: 1 inside the surface, 0 at an offset l0 beside its boundary) and the
    'facing' flag (the triangle normal is against nu)."""
    e1 = b - a; e2 = c - a
    nt = torch.cross(e1, e2, dim=-1); nt = nt / nt.norm(dim=-1, keepdim=True).clamp_min(1e-30)
    den = (nt * nu).sum(-1); face = den < -0.2
    g = (nt * (ps - a)).sum(-1) / torch.where(face, den, torch.full_like(den, -1.0))
    v = ps - g[:, None] * nu - a
    d11 = (e1 * e1).sum(-1); d12 = (e1 * e2).sum(-1); d22 = (e2 * e2).sum(-1); v1 = (v * e1).sum(-1); v2 = (v * e2).sum(-1)
    det = (d11 * d22 - d12 * d12).clamp_min(1e-300)
    l1 = (d22 * v1 - d12 * v2) / det; l2 = (d11 * v2 - d12 * v1) / det
    L = torch.stack([1.0 - l1 - l2, l1, l2], -1)
    dv = qc - ps
    lt = (dv - (dv * nt).sum(-1, keepdim=True) * nt + 1e-300).norm(dim=-1)
    u = (1.0 - lt / l0).clamp(0.0, 1.0); W = u * u * (3 - 2 * u)
    return g, L, W, face


def sliding_fn_ptn(x, SN, SW, DR, DS, GW, eps, T, R: float, mu, anchor_tri, anchor_L, anchor_ok, N: int, lam, tri_all, l0: float, fric: bool):
    """same arguments and results as sliding_fn_pt (the friction arguments are not used)."""
    ps, dA, nu = pt_geom_n(x[SN], SW, DR, DS, GW); k = eps * dA
    tri, Lc, qc, nf, d = _project(ps, T, x)
    g, L, W, face = slave_ray(ps, nu, x[tri[:, 0]], x[tri[:, 1]], x[tri[:, 2]], qc, l0)
    g = torch.where((d < R) & face, g, torch.full_like(g, -1.0))
    pn = k * smooth_pos(g + lam / k) * W
    fs = -pn[:, None] * nu
    f = torch.zeros(N, 3, dtype=x.dtype, device=x.device)
    f.index_add_(0, SN.reshape(-1), (SW[:, :, None] * fs[:, None, :]).reshape(-1, 3))
    f.index_add_(0, tri.reshape(-1), (-L[:, :, None] * fs[:, None, :]).reshape(-1, 3))
    return f, fs, pn, torch.zeros_like(g, dtype=torch.bool), g


def pair_forces_ptn(xe, SW, DR, DS, GW, eps, R, lam, l0):
    """force of one integration point on its chosen master triangle, same formula as sliding_fn_ptn; xe (n, 7, 3) = the
    four facet nodes, a, b, c. Returns nodal forces (n, 7, 3). Used for the (autodiff) tangent: every term depends on
    these seven nodes only, so the tangent is the exact one."""
    ps, dA, nu = pt_geom_n(xe[:, 0:4], SW, DR, DS, GW); k = eps * dA; a, b, c = xe[:, 4], xe[:, 5], xe[:, 6]
    Lc = closest_on_tris(ps[:, None], a[:, None], b[:, None], c[:, None])[:, 0]
    qc = Lc[:, 0:1] * a + Lc[:, 1:2] * b + Lc[:, 2:3] * c
    g, L, W, face = slave_ray(ps, nu, a, b, c, qc, l0)
    g = torch.where(((qc - ps).norm(dim=-1) < R) & face, g, torch.full_like(g, -1.0))
    fs = -(k * smooth_pos(g + lam / k) * W)[:, None] * nu
    return torch.cat([SW[:, :, None] * fs[:, None, :], -L[:, :, None] * fs[:, None, :]], 1)
