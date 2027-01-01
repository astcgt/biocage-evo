"""CYC24R build (pre-registration results/method/e10/CYC24R_PREREGISTRATION.md; PI pending item 112 A, option 甲): the case folder of the one second
computation of cycles 17 .. 24 of p110: platform human_study/al_v2/pilot_cyc24G/p110r, made from the CYC24 case p110. No FEBio run here.
Refused (nothing is written) unless start conditions 1 to 4 hold: CYC24 was read, its audit passes, p110 is 沒有答案 there, segment 1 reproduced run A,
segments 1 and 2 are gated and read (ops/cyc24r_read.py --conditions). A folder p110r that exists is never built over.
Order: (1) the hold file human_study/al_v2/gap_1208/cyc24r_hold_p110 is put in place, so that nothing starts the lane; a person removes it when start
conditions 1 to 6 are confirmed; (2) p110r_params.json and the case files of p110 are copied (no leg record, no marker, no result file);
(3) handover_S2.dmp is COPIED and compared with the registered sha256; (4) the leg folders w_S3 and w_S3b = the unused input folder p110/w_S3b;
(5) h24 preflight of the new folder; (6) gates -> <case>/relay_legs.json (ops/relay_run.py takes the leg input's sha256 from it) and
results/method/e10/cyc24r/build.json. The folder p110 is not changed: file list, sizes and times of everything and the sha256 of the record files are
compared before and after (result files are compared by size and time, they are not opened).
usage: python3 ops/cyc24r_build.py            build and gate; exit 0 only when every gate holds
       python3 ops/cyc24r_build.py --walk <tree>   the same steps in another tree that holds human_study/al_v2/pilot_cyc24G/p110 (stand-ins): the start
                                              conditions, h24 and the registered sha256 of the start file are left out; writes only under <tree>"""
import os, sys, json, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cyc24r_read as R
C = R.C; CASE_FILES = ('case.feb', 'case.json', 'cage_elems.npz', 'case.xplt', 'physio_schedule.json', 'split.json', 'launched_feb.sha256')
LEG_FILES = ('restart.feb', 'case.feb', 'case.json', 'cage_elems.npz', 'physio_schedule.json', 'window_drive.json'); RESULT = ('.xplt', '.dmp')
HOLD_TEXT = ('CYC24R hold (pre-registration CYC24R, start condition 7): the lane of the second computation of p110 does not start while this file is here. A person removes it only after: (1) to (4) python3 ops/cyc24r_read.py '
             '--conditions says met; (5) every card answers again, no card in the order is under repair, and the card-memory guard of PI pending item 112 (B) is settled and walked (marker file cyc24r_memory_guard_ok); '
             '(6) storagectl status was looked at and the storage line was told (150 to 185 GB). Then: bash ops/cyc24r_start.sh\n')


def snapshot(cd):
    """{path: (size, mtime_ns, sha256 of a record file)} of a case folder. Record files = everything but plot files, checkpoints and the logs inside the leg folders"""
    out = {}
    for d, _, fs in os.walk(cd):
        for f in fs:
            p = os.path.join(d, f); st = os.lstat(p); rel = os.path.relpath(p, cd); record = os.sep not in rel and not f.endswith(RESULT)
            out[rel] = (st.st_size, st.st_mtime_ns, C.sha(p) if record else None)
    return out


def main(root=None):
    P = root or C.P; base = R.case_dir(R.BASE, root); cd = R.case_dir(R.CASE, root); gates = {}
    if os.path.realpath(P) == os.path.realpath(C.P) and root: sys.exit('--walk needs a tree that is not the platform repository')
    if os.path.exists(cd) or os.path.exists(cd + '_params.json'): sys.exit('p110r exists: never built over')
    if not root:
        cond = R.conditions(C.jload(R.J24), R.audit_passes())
        if not cond['go']: sys.exit('not built (%s): %s' % (cond['state'], cond['why']))
    src = os.path.join(base, 'handover_S2.dmp'); want = R.HANDOVER_SHA if not root else C.sha(src)
    if C.sha(src) != want or (not root and os.path.getsize(src) != R.HANDOVER_BYTES): sys.exit('handover_S2.dmp of p110 is not the registered file: not built')
    before = snapshot(base); hold = os.path.join(P, C.A, 'gap_1208/cyc24r_hold_p110')
    if not os.path.exists(hold): open(hold, 'w').write(HOLD_TEXT)
    os.makedirs(cd); shutil.copyfile(base + '_params.json', cd + '_params.json')
    for f in CASE_FILES: shutil.copy2(os.path.join(base, f), os.path.join(cd, f))
    os.makedirs(os.path.join(cd, 'w_flexion'))
    for f in os.listdir(os.path.join(base, 'w_flexion')): shutil.copy2(os.path.join(base, 'w_flexion', f), os.path.join(cd, 'w_flexion', f))
    h = os.path.join(cd, 'handover_S2.dmp'); shutil.copyfile(src, h); st = os.lstat(h)
    gates['start file is a copy of the registered hand-over file (own inode, one link, same sha256)'] = not os.path.islink(h) and st.st_nlink == 1 and st.st_ino != os.stat(src).st_ino and C.sha(h) == want
    old = C.jload(os.path.join(base, 'relay_legs.json')); legs = {}
    for l in R.BUILT:
        wd = os.path.join(cd, 'w_' + l); os.makedirs(wd)
        for f in LEG_FILES: shutil.copy2(os.path.join(base, 'w_S3b', f), os.path.join(wd, f))
        legs[l] = dict(old['legs']['S3b']); s = C.sha(os.path.join(wd, 'restart.feb'))
        gates['%s: restart input is byte for byte the one of CYC24 segment 3' % l] = s == C.sha(os.path.join(base, 'w_S3/restart.feb')) == legs[l]['restart_sha256']
        gates['%s: runs from t 35.5 to 51.5 from the hand-over file beside it' % l] = (legs[l]['t0'], legs[l]['t1']) == (35.5, 51.5) and os.path.normpath(os.path.join(wd, legs[l]['archive'])) == h and '<Archive>../handover_S2.dmp</Archive>' in open(os.path.join(wd, 'restart.feb')).read()
    gates['model file is byte for byte the one of CYC24'] = C.sha(os.path.join(cd, 'case.feb')) == C.sha(os.path.join(base, 'case.feb'))
    gates['no leg record, marker or read folder came along'] = not [f for f in os.listdir(cd) if f.startswith(('started_at_', 'resources_', 'done_', 'launch_', 'gate_', 'handover_S1', 'read_', 'INTERRUPTED_', 'ALERT_'))]
    if not root:
        sys.path.insert(0, os.path.join(C.P, 'scripts/5_compute')); import h24_preflight as h24
        os.chdir(C.P); r = h24.check(os.path.relpath(cd, C.P)); gates['h24 preflight passes'] = bool(r['ok']) and bool(h24.valid(os.path.relpath(cd, C.P)))
        if not r['ok']: print('h24:', r['errors'])
        fresh = json.loads(__import__('subprocess').run([sys.executable, '-c', 'import sys, json; sys.path.insert(0, %r); import cyc24_read as C; print(json.dumps([list(C.DESIGNS), C.used_leg(C.paths("p110")[0], 3)]))' % os.path.dirname(os.path.abspath(__file__))],
                                                         capture_output=True, text=True).stdout)
        gates['CYC24 itself knows only p094 and p110, and its segment 3 of p110 is still the aborted leg'] = fresh == [['p094', 'p110'], 'S3']
    gates['the folder p110 is unchanged'] = snapshot(base) == before
    rec = dict(study='CYC24R', design=R.CASE, source=os.path.relpath(base, P), handover_sha256=want, legs=legs, gates=gates)
    json.dump(rec, open(os.path.join(cd, 'relay_legs.json'), 'w'), indent=1)
    if not root: os.makedirs(os.path.join(R.RES, 'cyc24r'), exist_ok=True); json.dump(rec, open(os.path.join(R.RES, 'cyc24r/build.json'), 'w'), indent=1)
    for k, v in gates.items(): print('gate %-96s %s' % (k, 'ok' if v else 'FAIL'))
    return 0 if all(gates.values()) else 1


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a: sys.exit(main())
    if len(a) == 2 and a[0] == '--walk': sys.exit(main(os.path.abspath(a[1])))
    sys.exit('cyc24r_build.py: unknown argument(s) %s; allowed: none, or --walk <tree>' % a)
