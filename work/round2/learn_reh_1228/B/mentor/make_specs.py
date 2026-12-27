"""Writes the seven specifications and their ablation twins (grammar primitives only, no custom field).
x, y relative to the footprint centroid (x + = front); s = distance to an endplate face. Heights in the text are measured from the faces, never absolute.
usage: python make_specs.py"""
import json, os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); EVO = os.path.abspath(HERE + '/../../../../..'); sys.path.insert(0, EVO + '/ops'); import geom_compile as G
BASE = 'human_study/al/meshes/cage_A_axial_mix_d0.800.npz'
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
_H = []
def gap(x, y):
    """mean gap height of the two base meshes at (x, |y|): only used to place mid-height parts"""
    if not _H:
        for d in ('0.800', '0.500'):
            F = G.fields(np.load(G.base_path(dict(base_mesh=BASE.replace('0.800', d))), allow_pickle=True)); m = F['layer'] == 0; _H.append((F['x'][m] - F['cx'], abs(F['y'][m] - F['cy']), F['hcol'][m]))
    return float(np.mean([h[np.argsort((X - x) ** 2 + (Y - y) ** 2)[:8]].mean() for X, Y, h in _H]))

def i01(twin):
    """horseshoe open at the rear; soft belly in an undercut groove, proud of the hard walls, on both faces"""
    shoe = lambda i, o=0.0: SUB(ring(i, o), box(-9, 0, 0, 2.0))
    walls = U(I(shoe(1.6, .2), both(.3)), I(shoe(1.8), both(.5)))
    belly = U(I(shoe(1.4, .4), both(0, .3)), I(shoe(1.2, .6), both(.3, .6)), I(shoe(1.4, .4), both(.6, .9)))
    save('I-01', twin, U(walls, belly), [] if twin else [R(belly, 0.0)],
         'Hard horseshoe frame, open at the rear. In its upper and lower face a groove with a narrow mouth and a wider bottom is filled with soft material; the soft belly alone touches the bone and stands 0.3 mm proud of the hard walls, with free space on both sides to spread into.',
         'Ablation twin of I-01: same frame, grooves, window, outline and contact faces; the filling of the grooves up to the bone face is the hard material of the frame, so it cannot bulge or spread.')

S02 = (dict(xh=-2.88, yh=3.2, dx=-.2, a=1.0, b=1.2, tb=.8, ts=.8, L=2.55), dict(xh=2.52, yh=2.8, dx=.2, a=1.0, b=1.0, tb=.6, ts=.6, L=2.15))
def i02(twin):
    """closed hard base frame on the lower bone; four hard struts in soft sleeves; four hard shoes on the upper bone; soft joint 0.4 mm at both strut ends"""
    base, sleeve, strut, shoes = [I(ring(1.4), bot(0, .6))], [], [], []; dy = .2; J = .4
    for p in S02:
        xh, yh, dx, a, b, tb, ts, L = (p[k] for k in ('xh', 'yh', 'dx', 'a', 'b', 'tb', 'ts', 'L')); xf, yf = (xh, yh) if twin else (xh - dx, yh - dy)
        x0, x1 = min(xh, xh - dx) - a - .4, max(xh, xh - dx) + a + .4; y0, y1 = yh - dy - b - .4, yh + b + .4            # one sleeve outline for the design and the twin
        sleeve.append(box(x0, x1, y0, y1)); base.append(I(box(x0, x1, y0, y1), bot(0, tb))); shoes.append(I(box(x0 - .2, x1 + .2, y0 - .2, y1 + .2), top(0, ts)))
        B = lambda x, y, m=0.0: box(x - a + m, x + a - m, y - b + m, y + b - m); xm = xh
        strut += [I(B(xf, yf, .2), bot(tb + J, tb + J + .25)), I(B(xf, yf), bot(tb + J + .25, tb + J + L / 3)), I(B(xm, yf), bot(tb + J + L / 3), top(ts + J + L / 3)),
                  I(B(xh, yh), top(ts + J + .25, ts + J + L / 3)), I(B(xh, yh, .2), top(ts + J, ts + J + .25))]
    save('I-02', twin, U(*base, *shoes, *sleeve), [R({'op': 'all'}, 0.0), R(U(*strut), 1.0), R(U(*base), 1.0), R(U(*shoes), 1.0)],
         'A closed hard base frame lies on the lower bone, four hard shoes lie on the upper bone. Between them stand four short hard struts, one per corner; the heads of the rear pair lie further to the rear and outside than their feet, the heads of the front pair further to the front and outside. Soft joints 0.4 mm thick at both strut ends and a soft sleeve around every strut hold all parts together.',
         'Ablation twin of I-02: same base frame, shoes, soft joints, soft sleeves and strut size; all four struts stand upright, every foot directly under its shoe.')

def fins(rows, w, y0, y1, theta, depth, twin, cap, mouth):
    """soft fins as rows across the front-back axis. rows = [(rear edge of the tip, +1 tip points to the rear | -1 to the front)]; one 0.2 mm column of lean per 0.2/tan(theta) mm of depth, at most
    'cap' columns (below that the root pocket goes straight down); below 'mouth' the slot is undercut by 0.2 mm on the side the tip points to, so that at least 0.4 mm of hard wall stays between two slots"""
    st = .2 / np.tan(np.radians(theta)); cuts = sorted({0.0, mouth, depth} | {st * (j + 1) for j in range(cap) if st * (j + 1) < depth}); out = []
    for x0, sg in rows:
        for lo, hi in zip(cuts, cuts[1:]):
            o = 0 if twin else .2 * sg * min(cap, int((lo + 1e-6) // st)); u = .2 if lo >= mouth - 1e-9 else 0.0
            out.append(I(box(x0 + o - (u if sg > 0 else 0), x0 + w + o + (u if sg < 0 else 0), y0, y1), both(lo, hi)))
    return U(*out)

def i03(twin):
    """closed hard ring with posts (holes through the ring wall at mid-height); rows of leaning soft fins on both faces, front row leaning forward"""
    side = I(ring(1.6), bx(-9, 4.42)); rear = bx(-9, -1.38); nose = bx(2.82, 4.42)
    step = lambda reg, ed, sg, a0: [I(reg, (bx(-9, e) if sg > 0 else bx(e, 9)), both(a0 + .22 * n)) for n, e in enumerate(ed)]      # hard stop surface with a 45 degree chamfer towards its free edges
    plate = U(I(side, bx(-9, 2.22), both(.4)), *[I(side, bx(2.22 + .2 * n, 2.42 + .2 * n), both(.62 + .22 * n)) for n in range(6)], *step(I(rear, bx(-9, 0)), (-1.98, -1.78, -1.58, -1.38), 1, .4),
              *step(I(nose, ys(0, 4.0)), (3.42, 3.22, 3.02, 2.82), -1, .4))
    f = lambda rows, reg: I(fins(rows, .8, 0, 9, 38, 1.02, twin, 2, .7), reg)
    F = U(f([(-4.38, 1), (-2.98, 1)], rear), f([(-1.58, 1), (-.18, 1), (1.22, 1)], side), f([(3.62, -1)], nose))
    holes = I(U(box(-1.18, .82, 3.0, 9), box(-9, -1.38, .4, 2.8)), both(1.45))
    save('I-03', twin, U(SUB(plate, holes), F), [R(F, 0.0)],
         'Closed hard ring on hard posts with a large central window. Rows of soft fins run across both faces and stand 0.4 mm proud of the hard surface between them (the hard stop). The tips of the side and rear rows lie further to the rear than their roots, the tips of the front row further to the front. The roots sit in slots of the hard ring that are wider at the bottom.',
         'Ablation twin of I-03: same ring, posts, window, hard stop, number, thickness and height of fins and the same tip patches; all fins stand upright, root and slot directly under or over the tip.')

def i04(twin):
    """half umbrella: hard rear pads on both bones; hard front head and ribs under a soft cover; soft hem and soft rear band"""
    pads = box(-9, -.98, 2.6, 9); front = bx(-.98, 9)
    head = box(2.22, 9, 0, 3.0); ribs = I(ring(.8), front); hem = SUB(I(ring(1.2), bx(1.02, 9)), U(ribs, head)); band = I(ring(.8), box(-9, 0, 0, 2.6)); H = U(head, ribs)
    save('I-04', twin, U(pads, H, hem, band), [R(U(hem, band), 0.0)] + ([] if twin else [R(I(H, both(0, .5)), 0.0)]),
         'Half-open umbrella seen from above: a hard head at the front, a hard rib along each side, a soft cloth hem between the ribs and the head and a soft band along the rear edge. Only the two pads at the rear left and right are hard from bone to bone; the head and the ribs carry a 0.5 mm soft cover on both faces.',
         'Ablation twin of I-04: same outline, ribs, hem, window and rear pads; the cover of the front head and the ribs is hard, so the front bears on both bones like the rear pads.')

def i06(twin):
    """flat hard ring at mid-height; two hard rear feet with a soft film; two soft front pads in shallow hard cups"""
    T = 1.2; r = lambda x, y: (gap(x, y) - T) / 2; xf, xc, yf, yc = -1.58, 1.82, 1.6, 1.0                      # front edge of the feet, rear edge of the cups, inner edges
    foot = [(0, 0, .6)] + [(k, .6 + .25 * (k - 1), .6 + .25 * k if k < 3 else 99) for k in (1, 2, 3)]
    foot = U(*[I(SUB(box(-9, xf - .2 * k, yf + .2 * k, 9), ring(.2)) if k else box(-9, xf, yf, 9), both(a, b)) for k, a, b in foot])
    pad = SUB(box(xc + .4, 9, yc + .4, 9), ring(.4)); rp = r(3.1, 2.6); inner = SUB(box(xc + .2, 9, yc + .2, 9), ring(.2)); cup = box(xc, 9, yc, 9)
    cups = U(I(cup, both(rp)), I(SUB(inner, pad), both(rp - .5)), I(SUB(cup, inner), both(rp - .25))); PAD = I(pad, both(0, rp)); core = []
    for y0, y1 in ((3.0, 4.4), (4.4, 5.0), (5.0, 5.6)):                                                          # side bars; brackets (about 45 degrees) at the posts and at the pads, never closer than 0.45 mm to the bone
        q = r(.1, min((y0 + y1) / 2, 5.3)); core.append(I(ring(1.4), box(xf - .6, xc + .4, y0, y1), both(q)))
        for k in range(1, 8): core.append(I(ring(1.4), box(xf - .6, xf - .6 + .2 * k, y0, y1), both(max(q - .26 * (8 - k), .45))))
        for k in range(1, 6): core.append(I(ring(1.4), box(xc + .4 - .2 * k, xc + .4, y0, y1), both(max(q - .26 * (6 - k), .45 if y1 < 4.5 else rp - .25 + .26 * max(k - 2, 0)))))
    q = r(-3.7, .8); core.append(I(ring(1.4), box(-9, xf, 0, yf + .6), both(q)))                                # rear cross bar
    for k in range(1, 7): core.append(I(ring(1.4), box(-9, xf, yf + .6 - .2 * k, yf + .6), both(max(q - .26 * (7 - k), .45))))
    core.append(I(ring(1.4), box(-9, xf, yf, 9), both(1.35))); core.append(I(ring(1.4), box(xc, 4.62, 0, yc), both(r(4.2, .5))))
    save('I-06', twin, U(foot, cups, PAD, *core), [R(PAD, 0.0)] * (not twin) + [R(I(U(foot, PAD), both(0, .4)), 0.0)],
         'Flat hard ring at mid-height, clear of both bones. At the rear left and right a short thick hard post widens at both ends into a foot that touches the bone through a 0.4 mm soft film. At the front left and right a shallow hard cup on each side of the ring holds a soft pad about 1.4 mm high that touches the bone.',
         'Ablation twin of I-06: same ring, feet, cups, pad outlines and window; the front pads are hard except for the outermost 0.4 mm soft film, the same build as the rear feet, so front and rear are equally stiff.')

def i09(twin):
    """closed hard frame with side rails, clear of the bone; one column of rearward leaning soft fins on every rail and face; soft printing ribs under the cross bars"""
    W = I(U(box(-9, 9, 3.0, 9), bx(-9, -3.18), bx(3.02, 9)), bx(-9, 4.22)); rows = [(-4.38 + 1.4 * i, 1) for i in range(6)]
    F = I(fins(rows, .8, 3.0, 9, 30, 1.1, twin, 2, .8), W)
    rib = lambda x0, x1, y: U(*[I(box(x0, x1, y - .2 - .2 * k, y + .2 + .2 * k), bot(a, b)) for k, a, b in ((0, 0, .2), (1, .2, .4), (2, .4, .5))])
    P = I(U(rib(-9, -3.18, 1.2), rib(3.02, 9, 1.0), rib(3.02, 9, 2.2)), W)
    save('I-09', twin, U(I(W, both(.5)), F, P), [R(F, 0.0), R(I(P, bot(0, .5)), 0.0)],
         'Closed hard rectangular frame with one large window. On the upper and lower side of both side rails stands one column of soft fins, 0.5 mm proud of the hard frame; every fin tip lies further to the rear than its root. The roots sit in slots that are wider at the bottom. Six narrow soft ribs under the front and rear cross bars are printing supports on the lower side only.',
         'Ablation twin of I-09: same frame, side rails, window, printing ribs, number, thickness and height of fins and the same tip patches; the fins stand upright, root and slot directly under or over the tip.')

def i10(twin, shift=None):
    """two hard arms (plates with a window) joined by two hard pivots; bone contact only at the rear jaw and the front handle; soft strip between the handles"""
    T, xj, xh, yr = 1.2, -1.98, 2.42, 2.8; frame = U(box(-9, 9, yr, 5.2), bx(-9, xj), bx(xh, 9)); midx = bx(xj, xh)
    foot = box(-.38, .02, yr, 5.2); arms = I(frame, U(both(.2, T), I({'op': 'not', 'of': midx}, both(0, .2)))); FT = I(foot, bot(0, .2))
    c = PIV[twin]; piv = [box(c - .8, c + .8, yr, 5.2)] + [I(box(c - .8 - .2 * k, c + .8 + .2 * k, yr, 5.2), top(0, T + .26 * (4 - k))) for k in (1, 2, 3)]
    strip = U(bx(3.42, 9), *[I(bx(3.42 - .2 * k, 9), top(0, T + .26 * (6 - k))) for k in range(1, 6)]); z = gap(3.8, 1.4) / 2
    stop = box(3.42, 4.22, .8, 2.0); slit = I(stop, bot(z - .25, z + .25)); inner = both(T)
    pil = []                                                                                                    # printing pillars between the rear jaws: neck 0.6 x 0.6 mm, widening upwards by one column per 0.26 mm
    for y in (1.4, 4.2):
        q = lambda i, j: box(-3.18 - .3 - .2 * i, -3.18 + .3 + .2 * i, y - .3 - .2 * j, y + .3 + .2 * j); pil.append(q(0, 0))
        for n, (i, j) in enumerate([(1, 0), (1, 1), (2, 1), (2, 2), (3, 2), (3, 3), (4, 3)]): pil.append(I(q(i, j), top(0, T + .26 * (7 - n))))
    pil = U(*pil)
    soft = I(U(SUB(strip, stop), pil), inner)
    save('I-10', twin, SUB(U(arms, FT, I(U(*piv), inner), soft, I(stop, inner)), slit), [R(U(soft, FT), 0.0), R(I(U(*piv), inner), 1.0)],
         'Two hard plates with a large window, one on each bone, joined at half height by one hard pivot on the left and one on the right. Only the rear jaw and the front handle of each plate touch the bone; the middle is set back by one layer. The pivots lie at one third of the distance from the rear to the front contact line. A soft strip lies between the front handles, with hard stop blocks 0.5 mm apart. Four thin soft pillars between the rear jaws and one soft rib under each side bar are printing supports.',
         'Ablation twin of I-10: same plates, jaw, handle, soft strip, stops, window and printing supports; both pivots, of the same size and shape, stand in the middle between the front and rear contact lines, so the lever ratio is 1:1.')
PIV = {False: -.98, True: .22}

if __name__ == '__main__':
    for t in (False, True):
        for f in (i01, i02, i03, i04, i06, i09, i10): f(t)
