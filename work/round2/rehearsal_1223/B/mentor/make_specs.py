"""Writes the specifications I-01..I-04 and their ablation twins (grammar primitives only, no custom field).
x, y relative to the footprint centroid (x + = front); s = distance to an endplate face. Usage: python make_specs.py"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__)); BASE = 'human_study/al/meshes/cage_A_axial_mix_d0.800.npz'
U = lambda *a: dict(op='union', of=list(a)); I = lambda *a: dict(op='intersect', of=list(a)); SUB = lambda a, b: dict(op='subtract', a=a, b=b)
r3 = lambda v: round(v, 3)
def bx(a, b): return dict(op='band', axis='x', lo=r3(a), hi=r3(b))
def by(a, b): return dict(op='band', axis='y', lo=r3(a), hi=r3(b))
def ys(a, b): return U(by(a, b), by(-b, -a))                       # both side arms
def box(x0, x1, y0, y1): return I(bx(x0, x1), by(y0, y1))
def sbox(x0, x1, y0, y1): return I(bx(x0, x1), ys(y0, y1))
def top(a, b): return dict(op='face', side='top', lo=r3(a), hi=r3(b))
def bot(a, b): return dict(op='face', side='bottom', lo=r3(a), hi=r3(b))
def both(a, b): return dict(op='face', side='both', lo=r3(a), hi=r3(b))
def ring(i, o=0.0): return dict(op='ring', outer=o, inner=i)
FR = (0.3, 0.4, 0.55, 0.7)      # radii per 0.24 mm of height: each ring of columns is carried by the one below (4-neighbour rule)
def foot(x, y, r, step=0.24):
    """soft printing foot: 0.4 mm on the lower face, widening 45 degrees up to the recessed frame; y = 0: one, else a left / right pair"""
    out = []; k = 0
    while k * step < r:
        q = dict(op='disk', cx=r3(x), cy=r3(y), r=FR[k]); q = q if y == 0 else U(q, dict(q, cy=r3(-y)))
        out.append(I(q, bot(k * step, min((k + 1) * step, r)))); k += 1
    return U(*out)
FEET = json.load(open(HERE + '/feet.json')) if os.path.exists(HERE + '/feet.json') else {}      # positions from place_feet.py
def feet_of(name, r): return U(*[foot(x, y, r) for x, y in FEET.get(name, [])]) if FEET.get(name) else dict(op='band', axis='x', lo=90, hi=91)
def R(where, v, mode='set'): return dict(where=where, value=v, mode=mode)
def save(name, solid, phi, mech, src):
    json.dump(dict(name=name, base_mesh=BASE, fabrication='interleave', solid=solid, phi=phi, mechanism=mech, source=src), open(f'{HERE}/{name}.spec.json', 'w'), indent=1, ensure_ascii=False)
idea = lambda i: json.load(open(f'{HERE}/../ideas/{i}.json'))['mechanism_one_sentence']

# ---------------------------------------------------------------- I-01 cork pads in the hollow
def i01(name, twin):
    r, cap = 0.8, 0.25; W = ring(2.0); m = lambda a, b: (0.64 - b, 0.64 - a) if twin else (a, b)      # mirror about the mid-length x = 0.32
    # pads: (x0, x1, y0, y1, long axis); y0 < 0 = the single middle pad, else a left / right pair
    pads = [(*((-4.2, -2.4) if not twin else (2.8, 4.6)), -1.2, 1.2, 'y'), (*((-4.0, -2.4) if not twin else (2.4, 4.0)), 1.6, 3.4, 'y'), (*m(-2.6, 0.2), 3.8, 5.4, 'x')]
    bodies, cells, cones = [], [], []
    for x0, x1, y0, y1, ax in pads:
        B = (lambda a, b, c, d, y0=y0: box(a, b, c, d) if y0 < 0 else sbox(a, b, c, d)); bodies.append(B(x0, x1, y0, y1))
        if ax == 'y':
            cells += [B(x0 + .4, x1 - .4, y0 + .4, y0 + .8), B(x0 + .4, x1 - .4, y1 - .8, y1 - .4)]; c = (x0 + .4, x1 - .4, y0 + .8, y1 - .8)
        else:
            cells += [B(x0 + .4, x0 + .8, y0 + .4, y1 - .4), B(x1 - .8, x1 - .4, y0 + .4, y1 - .4)]; c = (x0 + .8, x1 - .8, y0 + .4, y1 - .4)
        t = 0.0 if min(c[1] - c[0], c[3] - c[2]) < 0.7 else 0.2
        cones += [I(B(*c), both(0.6, r)), I(B(c[0] + t, c[1] - t, c[2] + t, c[3] - t), both(cap, 0.6))]
    F = I(W, both(r, 99)); P = I(U(*bodies), W, both(0, r)); C = I(U(*cells), both(0.4, r))
    feet = feet_of(name, r)
    solid = U(F, SUB(P, C), I(feet, W))
    phi = [R(both(0, r), 0.0), R(I(U(*cones), both(cap, r)), 1.0)]
    save(name, solid, phi, idea('I-01') if not twin else 'Ablation twin of I-01: same ring, recessed hard frame and soft pads; the pad pattern is mirrored front to back, outside the rear hollow.', 'arm B, idea I-01')
i01('I-01', False); i01('I-01t', True)

# ---------------------------------------------------------------- I-02 cam lobes
def lobe(side, xa, xp, hw, hub, zc, yb, step=0.2):
    """one lobe pair (left + right): envelope from the contact patch (xp +- hw at s = 0) to the hub (xa +- hub at s = zc); returns envelope, axle, soft sleeve"""
    f = top if side == 'top' else bot; env, axle, soft = [], [], []; n = round(zc / step)
    for k in range(n):
        s = (k + .5) * step; q = min(1.0, k / (n - 3)); L = xp - hw + q * ((xa - hub) - (xp - hw)); H = xp + hw + q * ((xa + hub) - (xp + hw)); sl = f(k * step, (k + 1) * step)
        env.append(I(sl, sbox(L, H, *yb))); dz = zc - s
        if dz < 0.7: a = (0.49 - dz * dz) ** .5; axle.append(I(sl, sbox(xa - a, xa + a, *yb)))
        if s > zc - 0.3: soft.append(I(sl, sbox(xa - 9, xa + 9, *yb), env[-1]))
        elif dz < 0.95: a = 1.1 * (1 - (dz / 0.95) ** 2) ** .5; soft.append(I(sl, sbox(xa - a, xa + a, *yb)))
    return U(*env), U(*axle), U(*soft)
def i02(name, e):
    r, zc = 0.6, 1.8; yL, yU = (2.8, 4.0), (4.4, 5.6); XP = (-2.2, 1.0); W = ring(1.2)
    beam = I(sbox(-3.4, 3.0, 2.8, 5.8), both(r, 99)); frame = U(I(W, both(r, 99)), beam); env, ax, so = [], [], []
    for xp in XP:
        for side, yb in (('top', yU), ('bottom', yL)):
            E_, A_, S_ = lobe(side, xp + e, xp, 0.9, 1.2, zc, yb); env.append(E_); ax.append(A_); so.append(S_)
    pocket = U(I(sbox(-3.8, 3.4, 4.0, 5.8), top(0, zc)), I(sbox(-3.8, 3.4, 2.6, 4.4), bot(0, zc)))         # room in which the lobes stand clear of the frame
    feet = feet_of(name, r)
    lobes = U(*env); solid = U(SUB(frame, pocket), lobes, I(feet, U(W, sbox(-3.4, 3.0, 4.4, 5.8))))
    phi = [R(I(feet, bot(0, r)), 0.0), R(lobes, 1.0), R(U(*so), 0.0), R(U(*ax), 1.0)]
    save(name, solid, phi, idea('I-02') if e else 'Ablation twin of I-02: same frame, lobes, contact patches and soft sleeves; each axle lies directly under or over its contact patch, so turning a lobe does not raise it.', 'arm B, idea I-02')
i02('I-02', 0.8); i02('I-02t', 0.0)

# ---------------------------------------------------------------- I-03 leaning feet
def i03(name, lean):
    r, hf, step = 0.6, 1.8, 0.2; W = U(SUB(ring(1.6), box(2.0, 9, -2.4, 2.4)), sbox(-3.4, 3.1, 2.4, 5.8)); yb, yp = (3.6, 5.8), (3.2, 5.8); frame = I(W, both(r, 99)); hard, soft, pock = [], [], []
    for xp in (-2.3, 1.3):
        for f in (top, bot):
            for k in range(10):
                lo, hi = k * step, min((k + 1) * step, hf)
                if lo >= hf: break
                c = xp + lean * (0 if k < 4 else 0.5 if k < 6 else 1); sl = f(lo, hi); w = 0.8 if k < 2 else 0.6 if k < 3 else 0.4
                hard.append(I(sl, sbox(c - w, c + w, *yb)))
                if k >= 3: pock.append(I(sl, sbox(min(c - 0.8, xp - 1.2 + 0.2 * (k - 3)), c + 0.8, *yp)))        # clear gap of 0.4 mm around the foot; its walls are the hard stops
                if k >= 7: soft.append(pock[-1])                                   # soft material only round the root (binder and torsion spring)
    H, S, PK = U(*hard), U(*soft), U(*pock)
    feet = feet_of(name, r)
    solid = U(SUB(frame, PK), H, S, I(feet, W)); phi = [R(bot(0, r), 0.0), R(S, 0.0), R(H, 1.0)]
    save(name, solid, phi, idea('I-03') if lean else 'Ablation twin of I-03: same horseshoe frame, feet, tips, soft surround and stops; every root lies directly under or over its own tip (no lean).', 'arm B, idea I-03')
i03('I-03', 0.4); i03('I-03t', 0.0)

# ---------------------------------------------------------------- I-04 clothes peg opened outwards
def i04(name, xr):
    r, g0, g1, x0 = 0.6, 1.7, 2.15, -0.6; W = U(SUB(ring(1.6), box(-9, -2.0, -2.8, 2.8)), sbox(-3.6, 2.6, 2.8, 5.8)); arms = I(W, both(r, 99))
    rid = I(U(I(bx(xr - 1.0, xr + 1.0), both(0, .3)), I(bx(xr - 1.2, xr + 1.2), both(.3, r))), ys(2.8, 5.4), W)
    gap = I(W, bot(g0, g1)); pivot = I(sbox(x0 - 0.4, x0 + 0.4, 3.0, 5.4), bot(g0, g1)); spring = I(W, bx(2.6, 9), both(1.2, 99))
    feet = feet_of(name, r)
    solid = U(arms, rid, I(feet, W)); phi = [R(both(0, r), 0.0), R(I(rid, both(.25, r)), 1.0), R(gap, 0.0), R(spring, 0.0), R(pivot, 1.0)]
    save(name, solid, phi, idea('I-04') if xr < x0 else 'Ablation twin of I-04: same arms, pivots, front spring, soft covers and ridges; the ridge pair lies the same distance in front of the pivot instead of behind it.', 'arm B, idea I-04')
i04('I-04', -2.4); i04('I-04t', 1.2)
