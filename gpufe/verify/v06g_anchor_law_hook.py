"""Development hook (no solver file is changed): anchor rule 'law' for friction_anchor='return_map'.
A node that slipped keeps the stretch ft / k, as the solver's return_map option intends, but the split of the stored
contact force into normal and tangential part uses the normal of the FORCE LAW (the interpolated vertex normal at the
closest point), and the anchor is put on the plane of the closest facet along that normal. The solver's own rule splits
with the facet normal; on a curved master surface the two normals differ and the stick trial of the next increment does
not start on the stored force. Nodes that were in stick keep their anchor (unchanged). Other nodes are anchored at the
point of the facet plane along the law normal (zero tangential trial).
install(): replaces contact.Pass.set_anchor for passes with rmap = True and node contact points."""
import torch, contact

ORIG = contact.Pass.set_anchor


def bary(P, a, b, c):
    v0, v1, v2 = b - a, c - a, P - a
    d00, d01, d11, d20, d21 = (v0 * v0).sum(-1), (v0 * v1).sum(-1), (v1 * v1).sum(-1), (v2 * v0).sum(-1), (v2 * v1).sum(-1)
    den = (d00 * d11 - d01 * d01).clamp_min(1e-300); v = (d11 * d20 - d01 * d21) / den; w = (d00 * d21 - d01 * d20) / den
    return torch.stack([1 - v - w, v, w], 1)


def geometry(p, x):
    tri, L, q, nf, d = p.project(x); ps = p.pos(x)
    vn = contact.vertex_normals(x, p.tri)
    g, n, W = contact.gap_normal(ps, q, L, vn[tri[:, 0]], vn[tri[:, 1]], vn[tri[:, 2]], p.l0)
    return tri, L, q, nf, d, ps, g, n


def set_anchor_law(self, x, keep_stretch=True):
    if not self.rmap or self.pt: return ORIG(self, x)
    tri, L, q, nf, d, ps, g, n = geometry(self, x)
    keep = self.stick & self.anchor_ok
    slipped = self.anchor_ok & ~self.stick & (self.force_n > 0) & (d < self.R)
    fs = self.force_t; ft = fs - (fs * n).sum(-1, keepdim=True) * n
    tau = torch.where(slipped[:, None], ft / (self.k * self.psf_last).clamp_min(1e-300)[:, None], torch.zeros_like(ft)) if keep_stretch else torch.zeros_like(ft)
    a, b, c = x[tri[:, 0]], x[tri[:, 1]], x[tri[:, 2]]
    y = ps + tau; al = -((y - a) * nf).sum(-1) / (n * nf).sum(-1).clamp_min(1e-12)
    Ln = bary(y + al[:, None] * n, a, b, c)
    self.anchor_tri = torch.where(keep[:, None], self.anchor_tri, tri)
    self.anchor_L = torch.where(keep[:, None], self.anchor_L, Ln)
    self.anchor_ok = keep | (d < self.R)


def install(): contact.Pass.set_anchor = set_anchor_law
