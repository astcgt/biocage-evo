"""Writes the six specifications and their ablation twins (grammar primitives only, no custom field).
x, y relative to the footprint centroid (x + = front); s = distance to an endplate face. usage: python make_specs.py"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__)); BASE = 'human_study/al/meshes/cage_A_axial_mix_d0.800.npz'
r3 = lambda v: round(v, 3)
U = lambda *a: dict(op='union', of=list(a)); I = lambda *a: dict(op='intersect', of=list(a)); SUB = lambda a, b: dict(op='subtract', a=a, b=b)
bx = lambda a, b: dict(op='band', axis='x', lo=r3(a), hi=r3(b)); by = lambda a, b: dict(op='band', axis='y', lo=r3(a), hi=r3(b))
ys = lambda a, b: by(-b, b) if a <= 0 else U(by(a, b), by(-b, -a))          # left and right
box = lambda x0, x1, y0, y1: I(bx(x0, x1), ys(y0, y1))
face = lambda side, a, b=99: dict(op='face', side=side, lo=r3(a), hi=r3(b))
both = lambda a, b=99: face('both', a, b); bot = lambda a, b: face('bottom', a, b)
ring = lambda i, o=0.0: dict(op='ring', outer=r3(o), inner=r3(i))
R = lambda where, v: dict(where=where, value=v, mode='set')
idea = lambda i: json.load(open(f'{HERE}/../ideas/{i}.json'))['mechanism_one_sentence']
def save(iid, twin, solid, phi, twin_text):
    n = iid + ('t' if twin else '')
    json.dump(dict(name=n, base_mesh=BASE, fabrication='interleave', solid=solid, phi=phi, mechanism=twin_text if twin else idea(iid), source=f'arm B, idea {iid}'), open(f'{HERE}/{n}.spec.json', 'w'), indent=1, ensure_ascii=False)

def i01(twin):
    """U frame, open at the rear; in each side wall two slots, each with a pair of hard struts on a thin neck, feet 0.2 mm behind the root"""
    frame = SUB(U(ring(1.6), box(-3.4, 3.2, 3.4, 5.8)), box(-9, -2.0, 0, 3.0)); slots, struts, soft, gap = [], [], [], []; dr = -0.2 if twin else 0.0
    for x1, zn in ((2.2, 1.95), (-1.0, 2.2)):
        yb = (3.4, 4.4); slots.append(box(x1 - 1.8, x1, 3.0, 4.8)); f = x1 - 0.9; r = x1 - 0.7 + dr      # centre of foot, centre of root
        soft.append(I(box(x1 - 1.8, f, *yb), both(1.3)))
        struts += [I(box(f - .5, f + .5, *yb), both(0, .4)), I(box(f - .3, f + .3, *yb), both(.4, 1.1)), I(box(r - .3, r + .3, *yb), both(1.1)), I(box(r + .3, x1, *yb), bot(zn, zn + .35))]
        if twin: struts.append(I(box(x1 - .2, x1, *yb), both(1.3)))              # wall moved back with the root: the neck keeps its length
    S, H = U(*soft), U(*struts); save('I-01', twin, U(SUB(frame, U(*slots)), S, H), [R(S, 0.0), R(H, 1.0)],
        'Ablation twin of I-01: same frame, slots, soft filler, necks and foot pads; every strut stands upright, its root directly under or over its foot pad.')

def i03(twin):
    """horseshoe open at the front; hard rear beam on both faces; side pads locked in hard undercut grooves; soft front layers"""
    W = SUB(U(ring(1.4), box(-9, -2.0, 0, 9)), box(1.4, 9, 0, 2.2)); side = bx(-2.0, 1.0); front = bx(1.0, 9)
    pads = I(side, U(both(0, .3), I(ring(1.0, .4), both(.3, .6)), I(ring(1.2, .2), both(.6, .9))))
    save('I-03', twin, W, [R(pads, 0.0)] + ([] if twin else [R(I(front, both(0, .8)), 0.0)]),
         'Ablation twin of I-03: same outline, window, rear beam and side pads; the soft layers on the front section are hard, so the front bears on both bones like the rear beam.')

def i08(twin):
    """closed D ring; soft gasket seated in a hard groove; hard cross ridge in front of the rear edge"""
    W = U(ring(1.2), box(-9, -2.2, 0, 9)); groove = U(ring(.8, .4), SUB(bx(-9, -2.6), ring(.4))); gasket = U(both(0, .3), I(groove, both(.3, .6)))
    ridge = U(I(bx(-3.6, -2.6), both(0, .2)), I(bx(-4.0, -2.2), both(.2, .4)), I(bx(-4.4, -1.8), both(.4, .6)))
    save('I-08', twin, W, [R(gasket, 0.0)] + ([] if twin else [R(ridge, 1.0)]),
         'Ablation twin of I-08: same frame, window and gasket; the hard cross ridge is replaced by the same soft gasket as on the neighbouring faces.')

def i10(twin):
    """closed ring: soft outer lip | groove | hard ridge | groove | soft inner lip, 0.4 mm each, on both faces; the hard ring is narrower at mid-height"""
    W = U(I(ring(2.0), both(0, .7)), I(ring(1.8), both(.7, .9)), I(ring(1.6), both(.9, 1.1)), I(ring(1.4), both(1.1, 1.3)), I(ring(1.2), both(1.3)))
    lips = U(ring(.4), ring(2.0, 1.6)); groove = I(U(ring(.8, .4), ring(1.6, 1.2), box(1.8, 2.02, 3.6, 3.8)), both(0, .4)); vent = I(lips, box(-.2, .2, 3.0, 9), both(0, .4))
    save('I-10', twin, SUB(W, U(groove, vent) if twin else groove), [R(I(lips, both(0, .6)), 0.0)],
         'Ablation twin of I-10: same ring, ridge, lips and grooves; every groove is vented by one 0.4 mm slot through each lip on the left and on the right.')

def i11(twin):
    """upper and lower hard ring; between them a hard pivot with a soft sleeve on each side and soft spring pads at the front and rear"""
    W = ring(1.6); B = ((2.4, 9, 1.7), (.8, 2.4, 1.8), (-.8, .8, 1.8), (-2.2, -.8, 1.9), (-3.2, -2.2, 2.1), (-9, -3.2, 2.3)); gap = U(*[I(bx(a, b), bot(z, z + .6)) for a, b, z in B])
    sleeve = box(-.6, .8, 3, 9); pivot = box(-.2, .4, 3, 9); pads = U(bx(1.8, 9), bx(-9, -2.0)); fill = U(sleeve, pads)
    save('I-11', twin, SUB(W, SUB(gap, fill)), [] if twin else [R(I(gap, fill), 0.0), R(I(gap, pivot), 1.0)],
         'Ablation twin of I-11: same shape; the soft pads and sleeves between the arms are hard, so the two arms are one rigid block that cannot rock or spring.')

def i16(twin):
    """low frame clear of the bone; four hard peaks per face with a thin soft cap; soft lip on the low front"""
    rec = .6; F = U(box(-9, -2.4, 0, 3.8), box(-9, 9, 2.0, 3.8), box(3.0, 9, 0, 3.8)); dx = 2.0 if twin else 0.0
    def peak(x0, x1, y0, y1): return [I(box(x0 - g, x1 + g, y0 - g, y1 + g), both(a, b)) for g, a, b in ((0, 0, .25), (.2, .25, .45), (.4, .45, rec))]
    P = U(*peak(-4.0, -2.6, 1.0, 3.6), *peak(-.4 + dx, 1.0 + dx, 2.0, 3.4)); lip = SUB(U(I(box(3.4, 9, 0, 3.8), both(0, .25)), I(box(3.2, 9, 0, 3.8), both(.25, .45)), I(box(3.0, 9, 0, 3.8), both(.45, 1.0))), P)
    foot = U(*[I(box(-1.2 - w, -1.2 + w, 2.8 - w, 2.8 + w), bot(a, b)) for w, a, b in ((.2, 0, .25), (.4, .25, .45), (.6, .45, rec))])
    save('I-16', twin, U(I(F, both(rec)), I(P, F), lip, foot), [R(I(foot, bot(0, rec)), 0.0), R(P, 1.0), R(I(P, both(0, .25)), 0.0), R(lip, 0.0)],
         'Ablation twin of I-16: same frame, rear peaks, soft caps and lip; the front pair of peaks stands 2.0 mm further forward, on the front slope.')
for t in (False, True):
    for f in (i01, i03, i08, i10, i11, i16): f(t)
