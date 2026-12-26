"""CYC24 build (pre-registration results/method/e10/CYC24_PREREGISTRATION.md; PI pending item 82, option 甲二): the relay cases of the 24-cycle
runs of p094 and p110. One case per design, platform human_study/al_v2/pilot_cyc24G/<p>, built from the design's stored run A of CYC8G
(human_study/al_v2/pilot_cyc8g56GNdt/<p>_gpu*, 6 threads) and started from run A's own insertion checkpoint (t 3.5), copied.
Three segments of 8 cycles; segment k runs t 3.5 + 16 (k - 1) -> 3.5 + 16 k with 3200 steps of 0.005, as run A's window:
  leg S1  = run A's restart input, byte for byte (cycles 1 .. 8; the third run of these cycles). A checkpoint is written at its end (-dump=2).
  leg S2  = cycles 9 .. 16: restart from <case>/handover_S1.dmp (the lane copies the gated checkpoint of segment 1 there); load curve 22 is
            redefined in the restart input with the deck's own 33 points, each time moved by +16 (values: the deck's text, unchanged).
  leg S3  = cycles 17 .. 24: restart from <case>/handover_S2.dmp; the deck's points moved by +32.
  legs S1b, S2b, S3b = the same inputs in their own folders: the ONE further start of a segment whose first start was stopped from outside.
Every other curve of the deck is constant from t 2.5 at the latest and is defined to t 100 or later (checked here); the run ends at t 51.5.
Steps: (1) scripts/5_compute/h47_restart_pilot.py build (the rebuilt deck must be byte-identical to run A's; h24 must pass); (2) the hard link
of the checkpoint is replaced by a COPY; (3) the six leg folders = the files of the built w_flexion with the leg's restart input; (4) gates,
written to <case>/relay_legs.json (ops/relay_run.py reads the leg inputs' sha256 from it) and to results/method/e10/cyc24/build.json.
No FEBio run here. The class human_study/al_v2/pilot_cyc24G/ must be in human_study/current_settings.json with the keys of pilot_cyc8g56GNdt.
usage: python3 ops/cyc24_build.py [p094] [p110]     build and gate; exit 0 only if every gate of every design passes
       python3 ops/cyc24_build.py --test             self-test of the text functions on the stored run A files; writes nothing"""
import os, sys, re, json, shutil, subprocess
PLAT = '/raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026'; EV = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(EV, 'ops')); import relayt_build as RB      # text functions only (curve_points, once, undo); nothing runs at import
A = 'human_study/al_v2'; CLS = 'pilot_cyc24G'; SRC_CLS = 'pilot_cyc8g56GNdt'
DESIGNS = {'p094': dict(A='p094_gpu3', B='p094r1_gpu3'), 'p110': dict(A='p110_gpu5', B='p110r1_gpu5')}
STEP = 0.005; N_SEG = 3200; CURVE = '22'; T0 = 3.5; SEG_T = 16.0; NSEG = 3; T_OTHER = 100.0
ARCHIVE = {1: '../case.dmp', 2: '../handover_S1.dmp', 3: '../handover_S2.dmp'}
LEGS = {'S%d%s' % (k, b): k for k in (1, 2, 3) for b in ('', 'b')}
assert RB.N_FULL == N_SEG and RB.CURVE == CURVE and RB.STEP == STEP


def seg_limits(k): return T0 + SEG_T * (k - 1), T0 + SEG_T * k


def moved_points(pts, k):
    """the deck's points of curve 22 moved by 16 (k - 1): [(t, value, text)]; the value text is the deck's"""
    sh = SEG_T * (k - 1); return [(t + sh, v, '%r,%s' % (t + sh, raw.split(',', 1)[1].strip())) for t, v, raw in pts]


def leg_text(restart, k, pts):
    """restart input of a leg of segment k. k = 1: the built input itself. k > 1: only the archive name and a LoadData section that redefines
    curve 22 from the start to the end of the segment (the deck's points, moved in time)."""
    if restart.count('<time_steps>%d</time_steps>' % N_SEG) != 1 or restart.count('<Archive>../case.dmp</Archive>') != 1: raise ValueError('not the 8-cycle restart input of the class')
    if k == 1: return restart
    t0, t1 = seg_limits(k); sel = moved_points(pts, k)
    if len(pts) != 33 or abs(sel[0][0] - t0) > 1e-9 or abs(sel[-1][0] - t1) > 1e-9 or sel[0][1] != 0.0 or sel[-1][1] != 0.0:
        raise ValueError('the curve points of the segment must start and end at neutral (value 0) on the segment limits')
    ld = '<LoadData><loadcurve id="%s" type="linear">%s</loadcurve></LoadData>' % (CURVE, ''.join('<point>%s</point>' % q[2] for q in sel))
    return RB.once(restart, '<Archive>../case.dmp</Archive>', '<Archive>%s</Archive>%s' % (ARCHIVE[k], ld))


def leg_points(text, pts, k):
    """the points the leg runs on, as text: the redefined curve of a later leg, the deck's curve for segment 1"""
    return [q[2] for q in RB.curve_points(text.replace('<LoadData>', '').replace('</LoadData>', ''))] if k > 1 else [q[2] for q in pts]


def other_curves_ok(feb_text, t_end):
    """every load curve of the deck other than 22: defined to t_end or later, and constant from the insertion end (t 3.5) on"""
    m = re.search(r'<LoadData>(.*?)</LoadData>', feb_text, flags=re.S); bad = []
    for cid, body in re.findall(r'<loadcurve id="(\d+)"[^>]*>(.*?)</loadcurve>', m.group(1), flags=re.S):
        if cid == CURVE or 'type="smooth"' in re.search(r'<loadcurve id="%s"[^>]*>' % cid, m.group(1)).group(0): continue      # smooth curves are material curves (ligament force against strain), not curves of time
        p = [tuple(float(a) for a in raw.split(',')) for raw in re.findall(r'<point>\s*([^<]+?)\s*</point>', body)]
        late = [v for t, v in p if t >= T0 - 1e-9]
        if p[-1][0] < t_end or len(set(late)) > 1 or (late and any(v != late[0] for t, v in p if t >= 2.5)): bad.append(cid)
    return bad


def selftest():
    for p, d in DESIGNS.items():
        src = os.path.join(PLAT, A, SRC_CLS, d['A']); r = open(os.path.join(src, 'w_flexion/restart.feb')).read(); deck = open(os.path.join(src, 'case.feb')).read(); pts = RB.curve_points(deck)
        assert len(pts) == 33 and pts[0][:2] == (3.5, 0.0) and pts[-1][:2] == (19.5, 0.0)
        t = {k: leg_text(r, k, pts) for k in (1, 2, 3)}
        assert t[1] == r and all(RB.undo(t[k]) == r for k in t) and all('<time_steps>3200</time_steps>' in t[k] for k in t)
        for k in (2, 3):
            q = RB.curve_points(t[k].replace('<LoadData>', '').replace('</LoadData>', '')); sh = 16.0 * (k - 1)
            assert '<Archive>%s</Archive><LoadData>' % ARCHIVE[k] in t[k] and len(q) == 33
            assert [(a - sh, v) for a, v, _ in q] == [x[:2] for x in pts] and [x[2].split(',')[1] for x in q] == [x[2].split(',')[1] for x in pts]
            assert q[0][0] == seg_limits(k)[0] and q[-1][0] == seg_limits(k)[1] and len(leg_points(t[k], pts, k)) == 33
        assert t[3].count('<point>51.5,0.0</point>') == 1 and t[2].count('<point>19.5,0.0</point>') == 1 and '<point>20.0,0.8</point>' in t[2]
        assert other_curves_ok(deck, seg_limits(NSEG)[1]) == [] and other_curves_ok(deck, 150.0) != []
        try: leg_text(r.replace('3200', '400'), 2, pts); raise AssertionError('another restart input was accepted')
        except ValueError: pass
        try: leg_text(r, 2, pts[:-1]); raise AssertionError('a curve that does not end at neutral on the segment limit was accepted')
        except ValueError: pass
    print('SELFTEST OK')


def build(p):
    import h24_preflight as h24
    d = DESIGNS[p]; SRC = os.path.join(A, SRC_CLS, d['A']); CD = os.path.join(A, CLS, p); src, cd = os.path.join(PLAT, SRC), os.path.join(PLAT, CD); gates = {}
    if any(os.path.exists(os.path.join(cd, 'started_at_' + l)) for l in LEGS): sys.exit('%s: a leg of this case has started: no rebuild' % p)
    S = json.load(open('human_study/current_settings.json'))['classes']
    if S.get('%s/%s/' % (A, CLS)) != S['%s/%s/' % (A, SRC_CLS)]: sys.exit('class %s/%s/ is not in human_study/current_settings.json with the keys of %s: not built' % (A, CLS, SRC_CLS))
    res = json.load(open(os.path.join(src, 'resources.json'))); gates['source run A ended normally with 6 threads'] = bool(res.get('normal')) and res.get('cores') == 6
    gates['stored run B exists (comparison of segment 1)'] = os.path.isfile(os.path.join(PLAT, A, SRC_CLS, d['B'], 'resources.json'))
    sha_src = h24.sha(os.path.join(src, 'case.dmp'))
    r = subprocess.run([sys.executable, 'scripts/5_compute/h47_restart_pilot.py', 'build', CD, SRC], capture_output=True, text=True)
    print(r.stdout.strip()[-300:], r.stderr.strip()[-300:]); gates['h47 build (deck byte-identical to run A, h24 pass)'] = r.returncode == 0
    if r.returncode != 0: return gates
    dmp = os.path.join(cd, 'case.dmp'); tmp = dmp + '.copy'; shutil.copy2(os.path.join(src, 'case.dmp'), tmp); os.replace(tmp, dmp)
    gates['checkpoint is a copy (other inode, one link, same content)'] = (os.stat(dmp).st_ino != os.stat(os.path.join(src, 'case.dmp')).st_ino and os.stat(dmp).st_nlink == 1 and h24.sha(dmp) == sha_src)
    base = open(os.path.join(cd, 'w_flexion/restart.feb')).read(); deck = open(os.path.join(cd, 'case.feb')).read(); pts = RB.curve_points(deck)
    gates['built restart input equals run A restart input'] = base == open(os.path.join(src, 'w_flexion/restart.feb')).read()
    gates['every other curve of time is constant after the insertion and defined past t 51.5'] = other_curves_ok(deck, seg_limits(NSEG)[1]) == []
    rec = dict(study='CYC24', design=p, source=SRC, source_run_B=os.path.join(A, SRC_CLS, d['B']), source_checkpoint_sha256=sha_src, step=STEP, legs={})
    for name, k in LEGS.items():
        wd = os.path.join(cd, 'w_' + name); os.makedirs(wd)
        for f in os.listdir(os.path.join(cd, 'w_flexion')):
            if f != 'restart.feb' and os.path.isfile(os.path.join(cd, 'w_flexion', f)): shutil.copy2(os.path.join(cd, 'w_flexion', f), wd)
        t = leg_text(base, k, pts); open(os.path.join(wd, 'restart.feb'), 'w').write(t); t0, t1 = seg_limits(k)
        gates['%s: only the declared edits' % name] = RB.undo(t) == base and (k > 1 or t == base)
        rec['legs'][name] = dict(segment=k, t0=t0, t1=t1, archive=ARCHIVE[k], time_steps=N_SEG, restart_sha256=h24.sha(os.path.join(wd, 'restart.feb')), curve_points=leg_points(t, pts, k), redefined=k > 1)
    for k in (1, 2, 3): gates['S%d and S%db inputs are identical' % (k, k)] = rec['legs']['S%d' % k]['restart_sha256'] == rec['legs']['S%db' % k]['restart_sha256']
    for k in (2, 3):
        q = [tuple(float(a) for a in x.split(',')) for x in rec['legs']['S%d' % k]['curve_points']]
        gates['S%d: redefined curve = the deck curve moved by %d' % (k, 16 * (k - 1))] = [(a - SEG_T * (k - 1), v) for a, v in q] == [x[:2] for x in pts]
    gates['h24 still valid with the leg folders'] = bool(h24.valid(CD))
    gates['stored run A checkpoint unchanged'] = h24.sha(os.path.join(src, 'case.dmp')) == sha_src
    rec['gates'] = gates; json.dump(rec, open(os.path.join(cd, 'relay_legs.json'), 'w'), indent=1)
    return gates


def main(designs):
    sys.path.insert(0, os.path.join(PLAT, 'scripts/5_compute')); os.chdir(PLAT); out = {}
    for p in designs:
        out[p] = build(p)
        for k, v in out[p].items(): print('%s gate %-78s %s' % (p, k, 'ok' if v else 'FAIL'))
    os.makedirs(os.path.join(EV, 'results/method/e10/cyc24'), exist_ok=True); f = os.path.join(EV, 'results/method/e10/cyc24/build.json')
    old = json.load(open(f)) if os.path.exists(f) else {}; old.update(out); json.dump(old, open(f, 'w'), indent=1)
    sys.exit(0 if all(all(g.values()) for g in out.values()) else 1)


if __name__ == '__main__':
    a = sys.argv[1:]
    if a == ['--test']: selftest()
    elif all(x in DESIGNS for x in a): main(a or list(DESIGNS))
    else: sys.exit('cyc24_build.py: unknown argument(s) %s; allowed: --test, or design names (%s)' % (a, ', '.join(DESIGNS)))
