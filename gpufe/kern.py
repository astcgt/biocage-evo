"""Pure element-force functions (one per material kind), written with unrolled 3x3 algebra so torch.compile fuses each
into a few GPU kernels. Same formulas as mech.py (verified against FEBio in gate 1); f = nodal internal forces (N, 3).
"""
import torch
import mech
from mech import mm3, T3, det3, inv3, tr3


def defgrad(xe, G):
    """F[e, g, i, j] = sum_n x[e, n, i] G[e, g, n, j]."""
    return (xe[:, None, :, :, None] * G[:, :, :, None, :]).sum(2)


def elem_forces(P, G, w):
    return (P[:, :, None, :, :] * G[:, :, :, None, :] * w[:, :, None, None, None]).sum((1, 4))     # (E, n, 3)


def assemble(P, G, w, conn, N):
    fe = elem_forces(P, G, w)
    f = torch.zeros(N, 3, dtype=P.dtype, device=P.device)
    f.index_add_(0, conn.reshape(-1), fe.reshape(-1, 3))
    return f


def cauchy_avg(P, F, J, w):
    sig = mm3(P, T3(F)) / J[..., None, None]
    return (sig * w[..., None, None]).sum(1) / w.sum(1)[:, None, None]


def neo(x, conn, G, w, mu, lam, N: int, want: bool = False):
    F = defgrad(x[conn], G); J = det3(F); C = mm3(T3(F), F)
    P = mm3(F, mech.S_neohookean(C, J, mu[:, None], lam[:, None]))
    f = assemble(P, G, w, conn, N)
    return (f, cauchy_avg(P, F, J, w)) if want else f


def ortho(x, conn, G, w, A, mu_a, lam_ab, N: int, want: bool = False):
    F = defgrad(x[conn], G); J = det3(F); C = mm3(T3(F), F)
    P = mm3(F, mech.S_ortho(C, A[:, None], mu_a, lam_ab))
    f = assemble(P, G, w, conn, N)
    return (f, cauchy_avg(P, F, J, w)) if want else f


def ortho_d(x, conn, G, w, D, N: int, want: bool = False):
    """orthotropic law with the constant moduli D = dS/dE (ortho_moduli): S = D : E, one contraction instead of the axis loops."""
    F = defgrad(x[conn], G); C = mm3(T3(F), F)
    E = 0.5 * (C - torch.eye(3, dtype=x.dtype, device=x.device))
    P = mm3(F, torch.einsum('eMJNL,egNL->egMJ', D, E))
    f = assemble(P, G, w, conn, N)
    return (f, cauchy_avg(P, F, det3(F), w)) if want else f


def hmfib(x, conn, G, w, mu, lam, beta, a0, ksi0, al0, be0, a1, ksi1, al1, be1, N: int, want: bool = False):
    F = defgrad(x[conn], G); J = det3(F); C = mm3(T3(F), F)
    S = mech.S_holmes_mow(C, J, mu[:, None], lam[:, None], beta[:, None])
    S = S + mech.S_fiber_exp_pow(C, a0[:, None], ksi0[:, None], al0[:, None], be0[:, None])
    S = S + mech.S_fiber_exp_pow(C, a1[:, None], ksi1[:, None], al1[:, None], be1[:, None])
    P = mm3(F, S)
    f = assemble(P, G, w, conn, N)
    return (f, cauchy_avg(P, F, J, w)) if want else f


def gentps(x, conn, G, w, V0, Gmod, k, Jm, Fp, N: int, want: bool = False):
    """uncoupled Gent with prestrain, FEBio three-field hex8 (FE3FieldElasticSolidDomain, FEPreStrainUncoupledElastic)."""
    F = defgrad(x[conn], G); J = det3(F)
    Jp = det3(Fp)
    Fh = mm3(F, Fp[:, None]); Jh = det3(Fh)
    Jbar = (J * w).sum(1) / V0
    JJ = Jbar * Jp
    p = k * torch.log(JJ) / JJ
    b = mm3(Fh, T3(Fh)) * Jh[..., None, None]**(-2.0 / 3.0)
    I1 = tr3(b)
    W1 = 0.5 * Gmod[:, None] * Jm[:, None] / (Jm[:, None] - I1 + 3.0).clamp_min(1e-9)
    T = b * W1[..., None, None]
    I = torch.eye(3, dtype=x.dtype, device=x.device)
    dev = T - (tr3(T) / 3)[..., None, None] * I
    sig = dev * (2.0 / Jh)[..., None, None] + p[:, None, None, None] * I
    P = J[..., None, None] * mm3(sig, T3(inv3(F, J)))
    f = assemble(P, G, w, conn, N)
    if want:
        return f, (sig * w[..., None, None]).sum(1) / w.sum(1)[:, None, None]
    return f


def springs(x, i, j, L0, cid, x0, dx, ys, N: int):
    """all nonlinear springs at once; ys (n_curves, S) sampled force curves (scale included), linear interpolation."""
    d = x[j] - x[i]; L = torch.sqrt((d * d).sum(-1)); DL = L - L0
    S = ys.shape[1]
    u = ((DL - x0[cid]) / dx[cid]).clamp(0, S - 1.000001)
    k0 = u.floor().long(); a = u - k0
    flat = ys.reshape(-1); base = cid * S
    Fm = flat[base + k0] * (1 - a) + flat[base + k0 + 1] * a
    fv = (Fm / L.clamp_min(1e-30))[:, None] * d
    f = torch.zeros(N, 3, dtype=x.dtype, device=x.device)
    f.index_add_(0, i, fv); f.index_add_(0, j, -fv)
    return f


# ------------------------------------------------------------------ element tangents (exact, by forward-mode autodiff)
def P_neo(xe, G, w, mu, lam):
    F = defgrad(xe, G); J = det3(F); C = mm3(T3(F), F)
    return mm3(F, mech.S_neohookean(C, J, mu[:, None], lam[:, None]))


def P_ortho(xe, G, w, A, mu_a, lam_ab):
    F = defgrad(xe, G); C = mm3(T3(F), F)
    return mm3(F, mech.S_ortho(C, A[:, None], mu_a, lam_ab))


def P_hmfib(xe, G, w, mu, lam, beta, a0, ksi0, al0, be0, a1, ksi1, al1, be1):
    F = defgrad(xe, G); J = det3(F); C = mm3(T3(F), F)
    S = mech.S_holmes_mow(C, J, mu[:, None], lam[:, None], beta[:, None])
    S = S + mech.S_fiber_exp_pow(C, a0[:, None], ksi0[:, None], al0[:, None], be0[:, None])
    S = S + mech.S_fiber_exp_pow(C, a1[:, None], ksi1[:, None], al1[:, None], be1[:, None])
    return mm3(F, S)


def P_gentps(xe, G, w, V0, Gmod, k, Jm, Fp):
    F = defgrad(xe, G); J = det3(F); Jp = det3(Fp)
    Fh = mm3(F, Fp[:, None]); Jh = det3(Fh)
    JJ = (J * w).sum(1) / V0 * Jp
    p = k * torch.log(JJ) / JJ
    b = mm3(Fh, T3(Fh)) * Jh[..., None, None]**(-2.0 / 3.0)
    W1 = 0.5 * Gmod[:, None] * Jm[:, None] / (Jm[:, None] - tr3(b) + 3.0).clamp_min(1e-9)
    T = b * W1[..., None, None]
    I = torch.eye(3, dtype=xe.dtype, device=xe.device)
    sig = (T - (tr3(T) / 3)[..., None, None] * I) * (2.0 / Jh)[..., None, None] + p[:, None, None, None] * I
    return J[..., None, None] * mm3(sig, T3(inv3(F, J)))


PFUN = dict(neo=P_neo, ortho=P_ortho, hmfib=P_hmfib, gentps=P_gentps)


def elem_tangent_ad(kind, xe, G, w, params, chunk=16384):
    """element stiffness K[e, a, i, b, j] = d f_e[a, i] / d x_e[b, j] by forward-mode autodiff, in chunks; the 3n tangent
    directions are batched with vmap (one pass instead of 3n).
    params: per-element tensors (first dim E) and constants (as a tuple; constants are passed through)."""
    Pf = PFUN[kind]; E_, n = xe.shape[0], xe.shape[1]
    out = []
    for s0 in range(0, E_, chunk):
        sl = slice(s0, s0 + chunk)
        pp = [p[sl] if torch.is_tensor(p) and p.dim() >= 1 and p.shape[0] == E_ else p for p in params]
        xs, Gs, ws = xe[sl], G[sl], w[sl]
        def fe(x_):
            return elem_forces(Pf(x_, Gs, ws, *pp), Gs, ws)
        T = torch.eye(3 * n, dtype=xs.dtype, device=xs.device).reshape(3 * n, 1, n, 3).expand(3 * n, xs.shape[0], n, 3)
        d = torch.func.vmap(lambda t: torch.func.jvp(fe, (xs,), (t,))[1])(T)       # (3n, e, n, 3): column (b, j) first
        out.append(d.permute(1, 2, 3, 0).reshape(xs.shape[0], n, 3, n, 3))
    return torch.cat(out)


# ------------------------------------------------------------------ element tangents in closed form
# K[e, a, i, b, j] = sum_g w_g A[iJ, jL] G[a, J] G[b, L], A = dP_iJ / dF_jL, written with per-Gauss-point node vectors
# (rows of X[e, g, (a, i)]) so that every term is one batched matrix product X^T diag(c) Y: no (E, g, 3n, 3n) intermediate.
# Checked against elem_tangent_ad (forward-mode autodiff of the gate 1 stress functions) in verify/v05_tangent.py.
def _xty(X, c, Y):
    """sum_g c[e, g] X[e, g, p] Y[e, g, q] -> (E, p, q)."""
    return torch.bmm((X * c[..., None]).transpose(1, 2), Y)


def _swap_ij(M, n):
    """M[(a, i), (b, j)] -> M[(a, j), (b, i)] (the 'crossed' terms h_b,i h_a,j)."""
    E_ = M.shape[0]
    return M.reshape(E_, n, 3, n, 3).permute(0, 1, 4, 3, 2).reshape(E_, 3 * n, 3 * n)


def _delta_ij(S_ab, n):
    """S[a, b] delta_ij -> (E, 3n, 3n)."""
    E_ = S_ab.shape[0]; I = torch.eye(3, dtype=S_ab.dtype, device=S_ab.device)
    return (S_ab[:, :, None, :, None] * I[None, None, :, None, :]).reshape(E_, 3 * n, 3 * n)


def K_neo(xe, G, w, mu, lam):
    E_, ng, n = G.shape[0], G.shape[1], G.shape[2]
    F = defgrad(xe, G); J = det3(F); Fit = T3(inv3(F, J))
    g = torch.einsum('egiJ,egaJ->egai', Fit, G).reshape(E_, ng, 3 * n)          # spatial shape-function gradients
    c1 = (mu[:, None] - lam[:, None] * torch.log(J)) * w
    K = _swap_ij(_xty(g, c1, g), n) + _xty(g, lam[:, None] * w, g)
    K = K + _delta_ij(torch.einsum('eg,egaJ,egbJ->eab', mu[:, None] * w, G, G), n)
    return K.reshape(E_, n, 3, n, 3)


def ortho_moduli(A, mu_a, lam_ab):
    """constant material tangent dS/dE (E, 3, 3, 3, 3) of the orthotropic law, with minor symmetry in the last pair
    (S is linear in E: the law is applied to the nine unit tensors)."""
    I = torch.eye(3, dtype=A.dtype, device=A.device); D = torch.zeros(A.shape[0], 3, 3, 3, 3, dtype=A.dtype, device=A.device)
    for N_ in range(3):
        for L_ in range(3):
            E1 = torch.zeros(3, 3, dtype=A.dtype, device=A.device); E1[N_, L_] = 1.0
            D[:, :, :, N_, L_] = mech.S_ortho((I + 2 * E1).expand(A.shape[0], 3, 3), A, mu_a, lam_ab)
    return 0.5 * (D + D.transpose(3, 4))


def K_ortho(xe, G, w, A, mu_a, lam_ab, D):
    E_, ng, n = G.shape[0], G.shape[1], G.shape[2]
    F = defgrad(xe, G); C = mm3(T3(F), F)
    S = torch.einsum('eMJNL,egNL->egMJ', D, 0.5 * (C - torch.eye(3, dtype=xe.dtype, device=xe.device)))
    T1 = torch.einsum('egiM,egaJ,eMJNL->egaiNL', F, G, D)
    K = torch.einsum('eg,egaiNL,egjN,egbL->eaibj', w, T1, F, G).reshape(E_, 3 * n, 3 * n)
    K = K + _delta_ij(torch.einsum('eg,egaJ,egJL,egbL->eab', w, G, S, G), n)
    return K.reshape(E_, n, 3, n, 3)


def K_gentps(xe, G, w, V0, Gmod, k, Jm, Fp):
    """uncoupled Gent with prestrain, three-field hex: with Gh = G Fp and Fh = F Fp the deviatoric part is a standard
    element (weights w / Jp); the pressure part is p(JJ) times the volume gradient (rank-one term + its geometric term)."""
    E_, ng, n = G.shape[0], G.shape[1], G.shape[2]
    Jp = det3(Fp); Gh = torch.einsum('egaJ,eJK->egaK', G, Fp)
    Fh = defgrad(xe, Gh); Jh = det3(Fh); H = T3(inv3(Fh, Jh))
    a = Jh**(-2.0 / 3.0); I1c = (Fh * Fh).sum((-2, -1)); I1 = a * I1c
    den = (Jm[:, None] - I1 + 3.0).clamp_min(1e-9)
    W1 = 0.5 * Gmod[:, None] * Jm[:, None] / den; W1p = W1 / den
    Q = Fh - (I1c / 3)[..., None, None] * H
    q = torch.einsum('egiJ,egaJ->egai', Q, Gh).reshape(E_, ng, 3 * n)
    h = torch.einsum('egiJ,egaJ->egai', H, Gh).reshape(E_, ng, 3 * n)
    ph = torch.einsum('egiJ,egaJ->egai', Fh, Gh).reshape(E_, ng, 3 * n)
    wd = w / Jp[:, None]
    K = _xty(q, 4 * W1p * a * a * wd, q) - _xty(q, (4.0 / 3.0) * W1 * a * wd, h) - _xty(h, (4.0 / 3.0) * W1 * a * wd, ph)
    K = K + _swap_ij(_xty(h, (2.0 / 3.0) * W1 * a * I1c * wd, h), n)
    K = K + _delta_ij(torch.einsum('eg,egaJ,egbJ->eab', 2 * W1 * a * wd, Gh, Gh), n)
    # pressure (mean dilatation): f_p = p(JJ) gv, gv = sum_g w J h; JJ = Jp / V0 sum_g w J
    J = Jh / Jp[:, None]; wJ = w * J
    JJ = wJ.sum(1) / V0 * Jp; p = k * torch.log(JJ) / JJ; dp = k * (1 - torch.log(JJ)) / JJ**2
    gv = (h * wJ[..., None]).sum(1)
    K = K + (dp * Jp / V0)[:, None, None] * gv[:, :, None] * gv[:, None, :]
    M = _xty(h, wJ * p[:, None], h)
    K = K + M - _swap_ij(M, n)
    return K.reshape(E_, n, 3, n, 3)


def elem_tangent(kind, xe, G, w, params, extra=None):
    """closed form where it exists (neo, ortho, gentps), forward-mode autodiff otherwise (hmfib)."""
    if kind == 'neo': return K_neo(xe, G, w, *params)
    if kind == 'ortho': return K_ortho(xe, G, w, *params, extra)
    if kind == 'gentps': return K_gentps(xe, G, w, *params)
    return elem_tangent_ad(kind, xe, G, w, params)
