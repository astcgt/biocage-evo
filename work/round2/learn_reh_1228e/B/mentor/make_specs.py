"""Writes the four specifications and their ablation twins (grammar primitives only, no custom field).
x, y relative to the footprint centroid (x + = front); s = distance to an endplate face. Heights are measured from the faces, never absolute.
usage: python make_specs.py"""
import json, os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); BASE = 'human_study/al/meshes/cage_A_axial_mix_d0.800.npz'
r3 = lambda v: round(float(v), 3)
U = lambda *a: dict(op='union', of=list(a)); I = lambda *a: dict(op='intersect', of=list(a)); SUB = lambda a, b: dict(op='subtract', a=a, b=b)
bx = lambda a, b: dict(op='band', axis='x', lo=r3(a), hi=r3(b)); by = lambda a, b: dict(op='band', axis='y', lo=r3(a), hi=r3(b))
ys = lambda a, b: by(-b, b) if a <= 0 else U(by(a, b), by(-b, -a))          # left and right
box = lambda x0, x1, y0, y1: I(bx(x0, x1), ys(y0, y1))
face = lambda side, a, b=99: dict(op='face', side=side, lo=r3(a), hi=r3(b))
both = lambda a, b=99: face('both', a, b); bot = lambda a, b=99: face('bottom', a, b); top = lambda a, b=99: face('top', a, b)
ring = lambda i, o=0.0: dict(op='ring', outer=r3(o), inner=r3(i))
R = lambda where, v: dict(where=where, value=v, mode='set')
idea = lambda i: json.load(open(f'{HERE}/../ideas/{i}.json'))['mechanism_one_sentence']
def save(iid, twin, solid, phi, real, twin_text):
    n = iid + ('t' if twin else '')
    json.dump(dict(name=n, base_mesh=BASE, fabrication='interleave', solid=solid, phi=phi, mechanism=twin_text if twin else idea(iid), realisation=real, source=f'arm B, idea {iid}'), open(f'{HERE}/{n}.spec.json', 'w'), indent=1, ensure_ascii=False)

# ---- I-01 ------------------------------------------------------------------------------------------------------------------------------------
RIDGE = (-3.98, -3.18, 2.4)          # rear ridge: x from, x to, half width in y
SIDE = ((1.62, 3.42, 4.2), (.82, 1.62, 4.8))      # side landings, two boxes per side: x from, x to, inner |y|
def i01(twin):
    """closed hard frame; hard ridge on the rear beam and two hard side landings reach both bones; everywhere else the frame is lowered under a soft pad with a straight groove"""
    W = U(ring(1.4), bx(-9, -2.58)); D, G = .8, .4                          # pad depth, depth of groove and of the free part of the pad
    land = U(box(RIDGE[0], RIDGE[1], 0, RIDGE[2]), *[I(ring(1.4), box(a, b, y, 9)) for a, b, y in SIDE])
    groove = U(box(-1.98, .42, 4.8, 5.2), box(4.02, 4.42, 0, 1.8))          # straight grooves in the pads: side pads front-back, front pad left-right
    seat = U(ring(.4), SUB(ring(1.4, 1.0), bx(-9, -2.58)), bx(-2.98, -2.58))   # hard rims of the shallow seat in which the lower half of a pad sits
    pad = SUB(I(W, both(0, D)), U(land, I(seat, both(G, D))))
    save('I-01', twin, SUB(W, I(groove, both(0, G))), [] if twin else [R(pad, 0.0)],
         'Closed hard frame with one large window. Only three places are hard from bone to bone: a hard ridge across the rear beam, behind the deepest part of the hollow, where the gap is nearly parallel, and one hard landing on each side beam near the front corner, where the gap narrows towards the rear. Everywhere else the hard frame is lowered by 0.8 mm and carries a soft pad with a straight groove, seated in a shallow hard recess.',
         'Ablation twin of I-01: same outline, window, ridge, side landings, grooves and contact faces; the pads are hard, so the frame bears on bone everywhere it touches, with no choice of landing site.')

# ---- I-02 ------------------------------------------------------------------------------------------------------------------------------------
P2, WS = .8, 2.4                     # plate thickness, width of the U (fence .4 + gap .4 + soft strip)
H1 = .72                             # inner offset of the first soft collar step under the upper plate
FT = 1.32                            # depth of the fence top below the upper bone
def i02(twin):
    """U open to the front: hard lower plate with outer fence, soft strip, hard upper plate; two S-shaped hard bands on the window side"""
    leg = SUB(bx(-9, 3.42), box(1.0, 9, 0, 2.0)); u = lambda i, o=0.0: I(ring(i, o), leg)
    low, up = I(u(WS), bot(0, P2)), I(u(WS, .2), top(0, P2)); fence = I(u(.4), bot(P2), top(FT)); mid = I(bot(P2), top(P2))
    strip = U(I(u(WS, .8), mid), I(u(WS, H1), top(P2, P2 + .52), bot(P2)), I(u(WS, .4), top(P2, P2 + .26), bot(P2)))
    yb = 5.6 - WS - .4; X0 = -.38; st = .21; path = [0, 1, 2, 3, 2, 1, 0, -1, -2, -3, -2, -1]; band = []      # S band: three columns long, two wide, one column of shift per layer
    for n, j in enumerate(path): band.append(I(box(X0 - .3 + .2 * j, X0 + .3 + .2 * j, yb - .4, yb), bot(P2 + st * n, P2 + st * (n + 1)), top(P2)))
    band.append(I(box(X0 - .3, X0 + .3, yb - .4, yb), bot(P2 + st * len(path)), top(P2))); band = U(*band)
    tab = box(X0 - .3, X0 + .3, yb - .4, 4.0); tabs = I(tab, U(bot(0, P2), top(0, P2)))
    save('I-02', twin, U(low, up, fence, strip, band, tabs), [] if twin else [R(strip, 0.0), R(U(band, tabs), 1.0)],
         'Sandwich in the shape of a U that is open at the front. One thin hard plate lies on each bone. Between the plates a soft strip runs along the whole U; it is low at the front and tall at the rear. On the outer edge of the lower plate stands a hard fence that ends about 0.5 mm below the upper plate. Two slender S-shaped hard bands on the window side join the two hard plates and let them shift against each other.',
         'Ablation twin of I-02: same U, plates, fence, clearance above the fence, S-shaped bands and window; the strip between the plates is hard, so the two plates cannot shift against each other.')

# ---- I-03 ------------------------------------------------------------------------------------------------------------------------------------
T3 = 1.2                             # plate thickness
COLS = ((-3.78, -1.98, 3.0, 4.6, 3, 1, 2, 3), (1.62, 3.02, 3.0, 4.6, 0, 2, 2, 3))      # spring columns (rear, front): x from, x to, |y| from, |y| to; collar steps to the rear, front, inside, outside
XP = -.38                            # pivot
def i03(twin):
    """two hard U plates joined by a hard ridge pivot in the middle of each arm; four soft spring columns with mushroom ends; hard stops; soft friction dots"""
    P = I(SUB(ring(2.4), box(1.0, 9, 0, 2.6)), box(-9, 3.42, 0, 5.2)); mid = both(T3); plates = I(P, both(0, T3))
    ridge = U(*[I(P, box(XP - 1.0 + .2 * k, XP + 1.0 - .2 * k, 2.8, 9), bot(T3), top(T3 + (1.0, .8, .6, 0)[k])) for k in range(4)])      # domed ridge; its neck, 0.8 mm front to back and about 0.6 mm long, meets the upper plate
    grow = lambda c, m: box(c[0] - m, c[1] + m, c[2] - m, c[3] + m)
    col = I(P, U(*[U(I(grow(c, 0), both(.85)), I(grow(c, .2), both(.5, .85))) for c in COLS]))
    fl = U(*[I(P, box(c[0] - .2 * min(k, c[4]), c[1] + .2 * min(k, c[5]), c[2] - .2 * min(k, c[6]), c[3] + .2 * min(k, c[7])), top(T3, T3 + .26 * (4 - k)), mid) for c in COLS for k in (1, 2, 3)])      # soft collars (45 degrees) that carry the upper plate while it is printed
    stops = U(I(P, box(-3.78, -2.18, 1.6, 2.4), bot(T3), top(T3 + .4)), I(P, box(.82, 1.22, 3.4, 4.8), bot(T3), top(T3 + .4)))
    pil = U(I(box(-3.58, -2.58, 0, .2), mid), *[I(P, box(-3.58 - .2 * k, -2.58 + .2 * k, 0, .2 + .2 * k), top(T3, T3 + .26 * (5 - k)), mid) for k in range(1, 5)])
    dots = I(P, both(0, .4), dict(op='bars', axis='x', pitch=1.4, width=.8, phase=-4.3), dict(op='bars', axis='y', pitch=1.4, width=.8, phase=-.4))
    save('I-03', twin, U(plates, ridge, col, fl, stops, pil), ([] if twin else [R(U(col, fl), 0.0)]) + [R(U(dots, pil), 0.0)],
         'Two hard U-shaped plates, open at the front, one on each bone. In the middle of each arm a hard ridge on the lower plate meets the upper plate in a narrow neck and acts as the pivot. In front of and behind the pivots stand four soft spring columns, held by mushroom ends inside the plates, that push the plates apart. Hard stops end 0.4 mm below the upper plate. Soft friction dots lie in both bone faces. One thin soft pillar in the middle of the rear is a printing support.',
         'Ablation twin of I-03: same plates, pivots, stops, friction dots, columns, mushroom ends and printing support; the four spring columns are hard, so the plates cannot tilt about the pivots or follow the bone.')

# ---- I-04 ------------------------------------------------------------------------------------------------------------------------------------
LEAN = 34.0; HB, HP = 1.4, 1.0       # lean angle in degrees; depth of the base top and of the post tops below the upper bone
ROWS = ((-3.78, 2.2, 4.4), (-2.38, 3.2, 5.2), (.62, 3.2, 5.2), (2.02, 2.2, 4.0))       # fins: rear edge of the tip, |y| from, |y| to
POSTS = ((-.38, .42, 3.2, 4.0), (-.38, .42, 4.4, 5.4), (2.22, 3.02, .6, 1.6))
def fin(x0, y0, y1, lean, w=1.0):
    """one soft fin per side: the tip patch stays, every 0.2 mm of shift to the front needs 0.2 / tan(lean) mm of depth; straight root 0.4 mm deep in a groove of the base"""
    st = .2 / np.tan(np.radians(lean)) if lean else 99; n = int((HB - .01) // st) if lean else 0; cut = [0.0] + [st * (j + 1) for j in range(n)] + [HB + .4]
    return [I(box(x0 + .2 * j, x0 + w + .2 * j, y0, y1), top(a, b)) for j, (a, b) in enumerate(zip(cut, cut[1:]))]
def i04(twin):
    """hard horseshoe base open at the rear, thick low ramp at the front edge; hard posts with soft caps 1 mm below the bone; rows of soft fins that lean to the rear"""
    B = SUB(ring(2.6), box(-9, 0, 0, 2.0)); base = I(B, top(HB)); fins = U(*[f for r in ROWS for f in fin(*r, 0 if twin else LEAN)])
    ramp = U(*[I(B, U(box(3.22 + .2 * k, 9, 0, 1.8), bx(4.02 + .2 * k, 9)), top(HB - .22 * (k + 1))) for k in range(2)])
    post = I(U(*[box(*p) for p in POSTS]), top(HP)); cap = I(post, top(HP, HP + .25))
    save('I-04', twin, U(base, ramp, post, fins), [R(U(fins, cap), 0.0)],
         'Hard horseshoe base on the lower bone, open at the rear, with a low thick ramp along its front edge and a large central window. On the base stand rows of soft fins that reach the upper bone; the upper end of every fin lies further to the rear than its root, which sits in a shallow groove of the base. Between the fins stand short hard posts with soft caps that end 1 mm below the upper bone.',
         'Ablation twin of I-04: same base, ramp, posts, caps, window, number, thickness and height of fins and the same contact patches on the upper bone; the fins stand upright, root and groove directly below the tip.')

if __name__ == '__main__':
    for t in (False, True):
        for f in (i01, i02, i03, i04): f(t)
