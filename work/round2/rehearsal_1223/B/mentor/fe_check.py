"""Small-strain voxel estimate used ONLY to choose repairs (not a score, not a platform result): the compiled part between two rigid bonded faces.
k_axial = N per mm of approach; foot_share = part of the lower-face force that passes the printing feet; clamp = change of the vertical face force (N,
+ = presses harder on the bone) per 0.1 mm of backward motion of the frame with both bones held. Materials: E_hard 625, E_soft 5.15, nu .35 / .45.
usage: python fe_check.py NAME ..."""
import sys, json, numpy as np, scipy.sparse as sp, scipy.sparse.linalg as sl, itertools
import check_lib as L
gp = np.array(list(itertools.product((-1, 1), repeat=3))) / 3 ** .5; sg = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1], [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]], float)
def stiff(X, E, nu):
    n = len(X); Ke = np.zeros((n, 24, 24)); lam, mu = E * nu / (1 + nu) / (1 - 2 * nu), E / 2 / (1 + nu)
    for g in gp:
        dN = np.stack([sg[:, i] * np.prod([1 + sg[:, j] * g[j] for j in range(3) if j != i], 0) / 8 for i in range(3)]); J = np.einsum('ia,nab->nib', dN, X); D = np.einsum('nij,ja->nia', np.linalg.inv(J), dN); w = np.abs(np.linalg.det(J))
        B = np.zeros((n, 6, 24)); B[:, 0, 0::3] = D[:, 0]; B[:, 1, 1::3] = D[:, 1]; B[:, 2, 2::3] = D[:, 2]; B[:, 3, 0::3] = D[:, 1]; B[:, 3, 1::3] = D[:, 0]; B[:, 4, 1::3] = D[:, 2]; B[:, 4, 2::3] = D[:, 1]; B[:, 5, 0::3] = D[:, 2]; B[:, 5, 2::3] = D[:, 0]
        C = np.zeros((n, 6, 6)); C[:, :3, :3] = lam[:, None, None]
        for i in range(3): C[:, i, i] += 2 * mu; C[:, i + 3, i + 3] = mu
        Ke += np.einsum('nki,nkl,nlj,n->nij', B, C, B, w, optimize=True)
    return Ke
for name in sys.argv[1:]:
    F, a, G = L.build(name, '0.500'); s = a['solid']; b = np.load(G.base_path(dict(base_mesh='human_study/al/meshes/cage_A_axial_mix_d0.500.npz')), allow_pickle=True)
    H = b['hexes'][s]; used, inv = np.unique(H, return_inverse=True); H = inv.reshape(H.shape); Q = b['Q'][used]; h = a['hard'][s]; lay = F['layer'][s]; K = F['K']
    Ke = stiff(Q[H], np.where(h, 625., 5.15), np.where(h, .35, .45)); dof = (H[:, :, None] * 3 + np.arange(3)).reshape(len(H), 24)
    A = sp.csr_matrix((Ke.ravel(), (np.repeat(dof, 24, 1).ravel(), np.tile(dof, (1, 24)).ravel())), shape=(3 * len(Q),) * 2)
    T = np.unique(H[lay == K - 1][:, 4:]); Bn = np.unique(H[lay == 0][:, :4]); u0 = np.zeros((len(Q), 3)); spec = json.load(open(f'{L.HERE}/{name}.spec.json'))
    def solve(fix, u):
        fr = np.setdiff1d(np.arange(3 * len(Q)), fix); Aff = A[fr][:, fr]; M = sp.diags(1 / Aff.diagonal()); x, i = sl.cg(Aff, -(A @ u)[fr], rtol=1e-9, maxiter=60000, M=M); u = u.copy(); u[fr] = x; return u, A @ u, i
    d3 = lambda n: (n[:, None] * 3 + np.arange(3)).ravel()
    u = u0.copy(); u[T, 2] = -.1; u, f, i = solve(d3(np.r_[T, Bn]), u.ravel()); k = -f[T * 3 + 2].sum() / .1
    X, Y = Q[Bn, 0] - F['cx'], Q[Bn, 1] - F['cy']; q = np.zeros(len(Bn), bool)
    for fx, fy in json.load(open(L.HERE + '/feet.json'))[name]: q |= (X - fx) ** 2 + (abs(Y) - fy) ** 2 < .35 ** 2
    fb = f[Bn * 3 + 2]; out = dict(name=name, k_axial=round(float(k), 1), loss_100N_mm=round(100 / float(k), 3), foot_share=round(float(fb[q].sum() / fb.sum()), 3), cg=i)
    zmid = (F['s_bot'] / F['hcol'])[s]; mid = 'I-03' in name; fr_el = h & (abs(zmid - .5) < (.06 if mid else .12)) & (mid | (abs(Q[H].mean(1)[:, 1] - F['cy']) < 2.2)); N = np.unique(H[fr_el])   # rigid frame part moved backward: the bars near the midline (I-03: the whole mid layer of the frame)
    u = u0.copy(); u[N, 0] = -.1; u, f, i = solve(np.r_[d3(np.r_[T, Bn]), d3(N)], u.ravel()); out.update(clamp_top=round(float(-f[T * 3 + 2].sum()), 3), clamp_bottom=round(float(f[Bn * 3 + 2].sum()), 3), drag_N=round(float(f[N * 3].sum()), 2), cg2=i)
    xt = Q[T, 0] - F['cx']; ft = -f[T * 3 + 2]
    print(json.dumps(out), flush=True)
