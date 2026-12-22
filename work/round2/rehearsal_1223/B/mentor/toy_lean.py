"""One leaning strut, upper end = tip (bonded to the bone), lower end = root (frame), root moved backward by 0.1 mm: vertical push on the bone."""
import re, sys, numpy as np, scipy.sparse as sp, scipy.sparse.linalg as sl
import check_lib as L
src = open(L.HERE + '/fe_check.py').read(); ns = {}; exec(src[:src.index('for name in')], ns); stiff = ns['stiff']; h = .1
def run(w, Lh, off, tipw, tiph=.4):
    nx, ny, nz = int(4 / h), 4, int(round(Lh / h)); id_ = lambda i, j, k: (i * (ny + 1) + j) * (nz + 1) + k; E = []
    for i in range(nx):
        for j in range(ny):
            for k in range(nz):
                x = -2 + (i + .5) * h; s = Lh - (k + .5) * h; inside = abs(x) < tipw / 2 if s < tiph else abs(x - off * (s - tiph) / (Lh - tiph)) < w / 2
                if inside: E.append([id_(i, j, k), id_(i + 1, j, k), id_(i + 1, j + 1, k), id_(i, j + 1, k), id_(i, j, k + 1), id_(i + 1, j, k + 1), id_(i + 1, j + 1, k + 1), id_(i, j + 1, k + 1)])
    E = np.array(E); I = np.arange((nx + 1) * (ny + 1) * (nz + 1)); P = np.stack([-2 + (I // ((ny + 1) * (nz + 1))) * h, (I // (nz + 1)) % (ny + 1) * .5, (I % (nz + 1)) * h], 1)
    u_, H = np.unique(E, return_inverse=True); H = H.reshape(E.shape); Q = P[u_]; K = stiff(Q[H], np.full(len(H), 625.), np.full(len(H), .35)); d = (H[:, :, None] * 3 + np.arange(3)).reshape(len(H), 24)
    A = sp.csc_matrix((K.ravel(), (np.repeat(d, 24, 1).ravel(), np.tile(d, (1, 24)).ravel()))); T = np.where(Q[:, 2] > Lh - 1e-6)[0]; R = np.where(Q[:, 2] < 1e-6)[0]; fix = np.r_[(T[:, None] * 3 + np.arange(3)).ravel(), (R[:, None] * 3 + np.arange(3)).ravel()]
    u = np.zeros(3 * len(Q)); u[R * 3] = -.1; fr = np.setdiff1d(np.arange(len(u)), fix); u[fr] = sl.spsolve(A[fr][:, fr], -(A @ u)[fr]); f = A @ u; return -f[T * 3 + 2].sum(), f[R * 3].sum()
for a in [(.8, 1.9, .4, 1.6), (.8, 1.9, 0, 1.6), (.8, 1.9, -.4, 1.6), (.4, 1.9, .4, 1.6), (.4, 1.9, .4, .4), (1.2, 1.9, .4, 1.6)]: print('stem %.1f height %.1f lean %.1f tip %.1f' % a, 'push on bone %.2f N, drag %.2f N' % run(*a))
