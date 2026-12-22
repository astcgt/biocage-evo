"""RELAYT build (pre-registration results/method/e10/RELAYT_PREREGISTRATION.md; PI pending item 82, option A): the trial case of the relay
mechanism for many-cycle windows. A relay = the cycles are run in legs; each leg is one FEBio restart that writes a checkpoint at its end
(-dump=2), and the next leg restarts from that checkpoint with the cycle curve (load curve 22) redefined in its restart input.
The trial repeats cycles 1 to 3 of the stored run A of p094 (CYC8G: human_study/al_v2/pilot_cyc8g56GNdt/p094_gpu3, 6 threads) from run A's own
insertion checkpoint:
  leg T1  = cycle 1 (t 3.5 -> 5.5): run A's restart input with time_steps 400 instead of 3200; checkpoint at the end.
  leg T2  = cycles 2 and 3 and a hold at neutral (t 5.5 -> 9.75): restart from the T1 checkpoint; load curve 22 redefined with the deck's own
            points of t 5.5 .. 9.5 (then constant 0); time_steps 850. In the hold (t 9.5 -> 9.75) the ORIGINAL curve would rotate C3 to
            0.4 x 0.126 rad; the redefined curve keeps it at neutral, so the hold shows which curve was in effect.
            The plot file T2 appends to is the small insertion plot file (48 MB), not the 18 GB file of T1.
  leg T2b = the same input as T2; it is used only if T2 ends before its first converged step; it appends to T1's plot file.
Steps here: (1) scripts/5_compute/h47_restart_pilot.py build (the rebuilt deck must be byte-identical to run A's; h24 must pass);
(2) the hard link of the checkpoint is replaced by a COPY (a leg writes checkpoints; the stored run A checkpoint must never be a link target);
(3) the leg folders w_T1, w_T2, w_T2b = the files of the built w_flexion with the edited restart input; (4) gates, written to relay_legs.json.
No FEBio run here.
usage: python3 ops/relayt_build.py           build and gate; exit 0 only if every gate passes
       python3 ops/relayt_build.py --test    self-test of the text functions on the stored run A files; writes nothing"""
import os, sys, re, json, shutil, subprocess
PLAT = '/raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026'
SRC = 'human_study/al_v2/pilot_cyc8g56GNdt/p094_gpu3'; CD = 'human_study/al_v2/pilot_relayT/p094'
STEP = 0.005; N_FULL = 3200; CURVE = '22'
LEGS = dict(T1=dict(t0=3.5, t1=5.5), T2=dict(t0=5.5, t1=9.75, curve_to=9.5, archive='../w_T1/leg_end.dmp'),
            T2b=dict(t0=5.5, t1=9.75, curve_to=9.5, archive='../w_T1/leg_end.dmp'))


def n_steps(leg): return int(round((leg['t1'] - leg['t0']) / STEP))


def curve_points(feb_text, cid=CURVE):
    """points of load curve cid of a 2.5 deck -> [(t, value, raw text)]"""
    m = re.search(r'<loadcurve id="%s"[^>]*>(.*?)</loadcurve>' % cid, feb_text, flags=re.S)
    if not m: raise ValueError('load curve %s not found' % cid)
    out = []
    for raw in re.findall(r'<point>\s*([^<]+?)\s*</point>', m.group(1)):
        t, v = (float(a) for a in raw.split(',')); out.append((t, v, raw))
    return out


def once(text, old, new):
    if text.count(old) != 1: raise ValueError('%r occurs %d times, expected once' % (old, text.count(old)))
    return text.replace(old, new)


def leg_text(restart, leg, pts=None):
    """restart input of a leg from the built 8-cycle restart input. Only the declared edits: time_steps; for a later leg the archive name and a
    LoadData section that redefines the cycle curve from the start of the leg to curve_to (after that the curve is constant = its last value)."""
    s = once(restart, '<time_steps>%d</time_steps>' % N_FULL, '<time_steps>%d</time_steps>' % n_steps(leg))
    if 'archive' in leg:
        sel = [p for p in pts if leg['t0'] - 1e-9 <= p[0] <= leg['curve_to'] + 1e-9]
        if not sel or abs(sel[0][0] - leg['t0']) > 1e-9 or abs(sel[-1][0] - leg['curve_to']) > 1e-9 or sel[0][1] != 0.0 or sel[-1][1] != 0.0:
            raise ValueError('the curve points of the leg must start and end at neutral (value 0) on the leg limits')
        ld = '<LoadData><loadcurve id="%s" type="linear">%s</loadcurve></LoadData>' % (CURVE, ''.join('<point>%s</point>' % p[2] for p in sel))
        s = once(s, '<Archive>../case.dmp</Archive>', '<Archive>%s</Archive>%s' % (leg['archive'], ld))
    return s


def undo(text):
    """the leg input with the declared edits taken back; must equal the built restart input (gate of the build and of the property test)"""
    s = re.sub(r'<LoadData>.*?</LoadData>', '', text, flags=re.S)
    s = re.sub(r'<Archive>[^<]*</Archive>', '<Archive>../case.dmp</Archive>', s)
    return re.sub(r'<time_steps>\d+</time_steps>', '<time_steps>%d</time_steps>' % N_FULL, s)


def selftest():
    r = open(os.path.join(PLAT, SRC, 'w_flexion/restart.feb')).read(); pts = curve_points(open(os.path.join(PLAT, SRC, 'case.feb')).read())
    assert len(pts) == 33 and pts[0][:2] == (3.5, 0.0) and pts[-1][:2] == (19.5, 0.0)
    a, b = leg_text(r, LEGS['T1']), leg_text(r, LEGS['T2'], pts)
    assert '<time_steps>400</time_steps>' in a and 'LoadData' not in a and undo(a) == r
    assert '<time_steps>850</time_steps>' in b and '<Archive>../w_T1/leg_end.dmp</Archive><LoadData>' in b and undo(b) == r
    q = curve_points(b.replace('<LoadData>', '').replace('</LoadData>', ''))
    assert [p[:2] for p in q] == [p[:2] for p in pts if 5.5 <= p[0] <= 9.5] and len(q) == 9
    for bad in (dict(t0=5.6, t1=9.75, curve_to=9.5, archive='x'), dict(t0=5.5, t1=9.75, curve_to=9.0, archive='x')):
        try: leg_text(r, bad, pts); raise AssertionError('a leg that does not start and end at neutral was accepted')
        except ValueError: pass
    print('SELFTEST OK')


def main():
    sys.path.insert(0, os.path.join(PLAT, 'scripts/5_compute')); os.chdir(PLAT); import h24_preflight as h24
    src, cd = os.path.join(PLAT, SRC), os.path.join(PLAT, CD); gates = {}
    if any(os.path.exists(os.path.join(cd, 'started_at_' + l)) for l in LEGS): sys.exit('a leg of this case has started: no rebuild')
    res = json.load(open(os.path.join(src, 'resources.json'))); gates['source run A ended normally with 6 threads'] = bool(res.get('normal')) and res.get('cores') == 6
    sha_src = h24.sha(os.path.join(src, 'case.dmp'))
    r = subprocess.run([sys.executable, 'scripts/5_compute/h47_restart_pilot.py', 'build', CD, SRC], capture_output=True, text=True)
    print(r.stdout.strip()[-300:], r.stderr.strip()[-300:]); gates['h47 build (deck byte-identical to run A, h24 pass)'] = r.returncode == 0
    if r.returncode != 0: print('BUILD GATES', gates); sys.exit(1)
    dmp = os.path.join(cd, 'case.dmp'); tmp = dmp + '.copy'; shutil.copy2(os.path.join(src, 'case.dmp'), tmp); os.replace(tmp, dmp)
    gates['checkpoint is a copy (other inode, one link, same content)'] = (os.stat(dmp).st_ino != os.stat(os.path.join(src, 'case.dmp')).st_ino
                                                                           and os.stat(dmp).st_nlink == 1 and h24.sha(dmp) == sha_src)
    base = open(os.path.join(cd, 'w_flexion/restart.feb')).read(); pts = curve_points(open(os.path.join(cd, 'case.feb')).read())
    gates['built restart input equals run A restart input'] = base == open(os.path.join(src, 'w_flexion/restart.feb')).read()
    rec = dict(source=SRC, source_checkpoint_sha256=sha_src, step=STEP, legs={})
    for name, leg in LEGS.items():
        wd = os.path.join(cd, 'w_' + name); os.makedirs(wd)
        for f in os.listdir(os.path.join(cd, 'w_flexion')):
            if f != 'restart.feb' and os.path.isfile(os.path.join(cd, 'w_flexion', f)): shutil.copy2(os.path.join(cd, 'w_flexion', f), wd)
        t = leg_text(base, leg, pts); open(os.path.join(wd, 'restart.feb'), 'w').write(t)
        gates['%s: only the declared edits' % name] = undo(t) == base
        rec['legs'][name] = dict(leg, time_steps=n_steps(leg), restart_sha256=h24.sha(os.path.join(wd, 'restart.feb')),
                                 curve_points=[p[2] for p in curve_points(t.replace('<LoadData>', '').replace('</LoadData>', ''))] if 'archive' in leg else None)
    gates['T2 and T2b inputs are identical'] = rec['legs']['T2']['restart_sha256'] == rec['legs']['T2b']['restart_sha256']
    gates['h24 still valid with the leg folders'] = bool(h24.valid(CD))
    gates['stored run A checkpoint unchanged'] = h24.sha(os.path.join(src, 'case.dmp')) == sha_src
    rec['gates'] = gates; json.dump(rec, open(os.path.join(cd, 'relay_legs.json'), 'w'), indent=1)
    for k, v in gates.items(): print('gate %-62s %s' % (k, 'ok' if v else 'FAIL'))
    sys.exit(0 if all(gates.values()) else 1)


if __name__ == '__main__':
    selftest() if '--test' in sys.argv else main()
