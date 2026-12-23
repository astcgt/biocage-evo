"""F13FRIC2: re-read of the F13FRIC runs with a valid reference for gate 2 (pre-registration results/method/fric/F13FRIC2_PREREGISTRATION.md).
No FEBio run. The first read (F13FRIC) was void: its reference copy of compare.json was older than the tied merge it copies columns from.

Three steps, in this order, each once:
  reference   builds a mirror of this repository's result folder, runs ops/fric_compare.py there with the F13FRIC window folders of the four
              designs withheld (FRIC_COMPARE_WITHHOLD) and without f13fric.json: the comparison file 'as if F13FRIC had no input', from today's
              inputs. Gate R: against the live (committed) compare.json every difference of an other-design row must be a tied comparison field whose
              new value equals the tied merge; the rows of the four designs must not differ outside those fields. Writes f13fric2_ref/ and f13fric2.json.
  live        only after the PI's answer to pending item 88. Checks that the tied merge and the live compare.json are the ones of the reference step,
              runs ops/fric_compare.py (the normal run, the four designs included), then gate 2R: every other-design row equal to the reference row
              (every field, difference 0) and every other-design verdict equal. Not met -> 作廢.
  final       after ops/e07_batch.py, ops/replicate_agreement.py, ops/verdict_chain.sh: class of each of the four designs, study verdict by the rule of
              F13FRIC (通過 = at least 2 of 4 left the open list; 不通過 = 0 or 1; 作廢 = gate 2R failed).
usage: python3 ops/f13fric2_read.py reference|live|final|--test
"""
import hashlib, json, math, os, shutil, subprocess, sys, time
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); P = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026')
OUT = os.path.join(E, 'results/method/fric'); SPLIT = os.path.join(E, 'results/method/split'); F2 = os.path.join(OUT, 'f13fric2.json'); REF = os.path.join(OUT, 'f13fric2_ref')
MIRROR = os.path.join(P, 'human_study/al_v2/gap_1208/f13fric2_mirror'); MERGE = os.path.join(SPLIT, 'best_by_design_merged.json')
DESIGNS = ('p048', 'p115', 'p003', 'p027'); F13_SETS = ('pilot_mu03GrN', 'pilot_mu03Grdt')
TIED = ('tied_mu_squeeze', 'tied_slip_bound_mm', 'tied_translation_mm', 'tied_source')
key = lambda r: (r['set'], r['design'], r.get('case_dir'), r['window'])


def stale_read_files(method=None):
    """Per-window read files of the F13FRIC sets and designs that stand in the live result folders (the chain programs reuse such a file when it
    exists). The void read left 47 of them; they were moved to f13fric_void_1223/ (note 1 of the pre-registration): the live step reads anew."""
    import glob
    m = method or os.path.dirname(OUT); out = []
    for d in ('fric', 'fric/e07', 'fric/compression_under_friction_cache', 'obs01'):
        out += [f for s in F13_SETS for p in DESIGNS for f in glob.glob(os.path.join(m, d, f'*{s}__{p}__*'))]
    return sorted(out)

sha = lambda f: hashlib.sha256(open(f, 'rb').read()).hexdigest()


def tied_fields(t):
    """the four tied comparison fields of a compare.json row, as ops/fric_compare.py writes them from one entry of the tied merge (None when absent)"""
    if not t: return dict.fromkeys(TIED)
    return dict(tied_mu_squeeze=t['mu_squeeze'], tied_slip_bound_mm=t['one_face_slip_bound_mm'], tied_translation_mm=math.hypot(*t['cage_translation_tied_mm'][:2]), tied_source=t['source'])


def gate_r(ref_rows, old_rows, merge, designs=DESIGNS):
    """Is the reference the old comparison file brought up to date and nothing else? Every row key equal; a row may differ from the old row only in
    tied comparison fields, and then the reference value must be the tied merge's value. Holds for the rows of the four designs too (withheld = unchanged)."""
    a, b = {key(r): r for r in ref_rows}, {key(r): r for r in old_rows}; bad, upd = [], []
    for k in sorted(set(a) | set(b), key=str):
        if k not in a or k not in b: bad.append(dict(row=' '.join(map(str, k)), why='row in one file only')); continue
        diff = sorted(f for f in set(a[k]) | set(b[k]) if a[k].get(f) != b[k].get(f))
        if not diff: continue
        want = tied_fields((merge.get(k[1]) or {}).get(k[3]))
        if any(f not in TIED for f in diff): bad.append(dict(row=' '.join(map(str, k)), why='a field outside the tied comparison fields differs', fields=diff))
        elif any(a[k].get(f) != want[f] for f in diff): bad.append(dict(row=' '.join(map(str, k)), why='the tied value is not the tied merge value', fields=diff))
        else: upd.append(dict(row=' '.join(map(str, k)), fields=diff, four=k[1] in designs))
    return dict(ok=not bad, rows=len(a), rows_brought_up_to_date=upd, not_explained=bad[:30], n_not_explained=len(bad))


def gate_2r(ref_rows, live_rows, ref_verd, live_verd, designs=DESIGNS):
    """Gate 2R: every row of a design other than the four equal in every field to the reference row; every other-design verdict equal."""
    a = {key(r): r for r in ref_rows if r['design'] not in designs}; b = {key(r): r for r in live_rows if r['design'] not in designs}
    rows = sorted(' '.join(map(str, k)) for k in set(a) | set(b) if a.get(k) != b.get(k))
    verd = sorted(p for p in (set(ref_verd) | set(live_verd)) - set(designs) - {'_meta'} if ref_verd.get(p) != live_verd.get(p))
    return dict(ok=not rows and not verd, rows_other_designs=len(b), rows_that_differ=rows[:30], n_rows_that_differ=len(rows), verdicts_that_differ=verd[:30])


def study_verdict(gate_ok, n_left): return '作廢' if not gate_ok else ('通過' if n_left >= 2 else '不通過')


def build_mirror():
    """A second repository root whose result folder is a copy: fric_compare finds its output folder from its own path, so a run started through
    the mirror writes there. Program folders and the tied merge folder are links (read only by fric_compare); the friction result folder is copied
    file by file (top level only, times kept) without the F13FRIC record and without the read files of the withheld windows."""
    m = os.path.join(MIRROR, 'biocage-evo')
    if os.path.exists(MIRROR): sys.exit('the mirror folder exists: the reference step was already started (one run)')
    os.makedirs(os.path.join(m, 'results/method/fric'))
    for d in ('ops', 'methods', 'common'): os.symlink(os.path.join(E, d), os.path.join(m, d))
    os.symlink(SPLIT, os.path.join(m, 'results/method/split'))
    skip = lambda f: f.startswith('f13fric') or any(f.startswith(f'{s}__{p}__') for s in F13_SETS for p in DESIGNS)
    n = 0
    for f in sorted(os.listdir(OUT)):
        if os.path.isfile(os.path.join(OUT, f)) and not skip(f): shutil.copy2(os.path.join(OUT, f), os.path.join(m, 'results/method/fric', f)); n += 1
    return m, n


def reference():
    if os.path.exists(F2): sys.exit('f13fric2.json exists: the reference step was already made')
    before = os.path.join(OUT, 'f13fric_before')
    for n, d in (('compare.json', OUT), ('verdicts.json', OUT), ('comp_by_design_merged.json', SPLIT)):
        if sha(os.path.join(d, n)) != sha(os.path.join(before, n)): sys.exit(f'live {n} is not the file of before the void read: restore it first')
    m, n = build_mirror(); wh = ' '.join(f'{s}/{p}' for s in F13_SETS for p in DESIGNS); t0 = time.time()
    r = subprocess.run([sys.executable, os.path.join(m, 'ops/fric_compare.py'), '2'], env=dict(os.environ, FRIC_COMPARE_WITHHOLD=wh, OMP_NUM_THREADS='1'), capture_output=True, text=True)
    open(os.path.join(MIRROR, 'reference_run.log'), 'w').write(r.stdout + '\n--- stderr ---\n' + r.stderr)
    if r.returncode or 'WITHHELD' not in r.stdout: sys.exit(f'the reference run failed (exit {r.returncode}): see {MIRROR}/reference_run.log')
    mo = os.path.join(m, 'results/method/fric'); os.makedirs(REF)
    for f in ('compare.json', 'verdicts.json', 'small_step_slots.json'): shutil.copy2(os.path.join(mo, f), os.path.join(REF, f))
    ref = json.load(open(os.path.join(REF, 'compare.json'))); old = json.load(open(os.path.join(OUT, 'compare.json'))); g = gate_r(ref, old, json.load(open(MERGE)))
    vr, vo = json.load(open(os.path.join(REF, 'verdicts.json'))), json.load(open(os.path.join(OUT, 'verdicts.json')))
    g['verdicts_that_differ_from_the_live_file'] = sorted(p for p in (set(vr) | set(vo)) - {'_meta'} if vr.get(p) != vo.get(p)); g['ok'] = bool(g['ok'] and not g['verdicts_that_differ_from_the_live_file'])
    f13_seen = sorted(k for k in map(key, ref) if k[0] in F13_SETS and k[1] in DESIGNS)
    g['f13fric_rows_in_the_reference'] = [' '.join(map(str, k)) for k in f13_seen]; g['ok'] = bool(g['ok'] and not f13_seen)
    newer = os.path.getmtime(os.path.join(mo, 'compare.json')) > os.path.getmtime(MERGE); g['reference_newer_than_the_tied_merge'] = newer; g['ok'] = bool(g['ok'] and newer)
    o = dict(prereg='results/method/fric/F13FRIC2_PREREGISTRATION.md', reference=dict(made=time.strftime('%Y-%m-%d %H:%M'), wall_s=round(time.time() - t0, 1), withheld=wh.split(), files_copied_into_the_mirror=n,
             tied_merge_sha256=sha(MERGE), live_compare_sha256=sha(os.path.join(OUT, 'compare.json')), reference_compare_sha256=sha(os.path.join(REF, 'compare.json')), gate_R=g))
    json.dump(o, open(F2, 'w'), indent=1, ensure_ascii=False)
    print('gate R', 'ok' if g['ok'] else 'FAIL', '| rows', g['rows'], '| rows brought up to date', len(g['rows_brought_up_to_date']), [x['row'] for x in g['rows_brought_up_to_date']],
          '| not explained', g['n_not_explained'], g['not_explained'][:5], '| verdicts that differ', g['verdicts_that_differ_from_the_live_file'], '| F13FRIC rows in the reference', len(f13_seen))


def live():
    o = json.load(open(F2)) if os.path.exists(F2) else sys.exit('no f13fric2.json: run the reference step first')
    if 'live' in o: sys.exit('the live step was already made (one read)')
    if not o['reference']['gate_R']['ok']: sys.exit('gate R failed: the reference is not valid, no live run')
    if not os.path.exists(os.path.join(OUT, 'F13FRIC2_GO')): sys.exit('no file results/method/fric/F13FRIC2_GO: the live step waits for the PI answer to pending item 88 (write the answer and its date into that file)')
    if stale_read_files(): sys.exit(f'{len(stale_read_files())} per-window read files of the F13FRIC windows stand in the live result folders (left by an earlier read): the live step reads the windows anew. Refused')
    if sha(MERGE) != o['reference']['tied_merge_sha256']: sys.exit('the tied merge changed since the reference step: the reference is older than its inputs. Refused')
    if sha(os.path.join(OUT, 'compare.json')) != o['reference']['live_compare_sha256']: sys.exit('live compare.json changed since the reference step. Refused')
    keep = os.path.join(OUT, 'f13fric2_before'); os.makedirs(keep)
    for n, d in (('verdicts.json', OUT), ('compare.json', OUT), ('comp_by_design_merged.json', SPLIT)): shutil.copy2(os.path.join(d, n), os.path.join(keep, n))
    r = subprocess.run([sys.executable, os.path.join(E, 'ops/fric_compare.py'), '2'], env=dict(os.environ, OMP_NUM_THREADS='1'), capture_output=True, text=True, cwd=E)
    open(os.path.join(OUT, 'f13fric2_live_run.log'), 'w').write(r.stdout[-200000:] + '\n--- stderr ---\n' + r.stderr[-20000:])
    if r.returncode: sys.exit(f'the live run of fric_compare failed (exit {r.returncode}): restore the result files; see f13fric2_live_run.log')
    g = gate_2r(json.load(open(os.path.join(REF, 'compare.json'))), json.load(open(os.path.join(OUT, 'compare.json'))), json.load(open(os.path.join(REF, 'verdicts.json'))), json.load(open(os.path.join(OUT, 'verdicts.json'))))
    o['live'] = dict(made=time.strftime('%Y-%m-%d %H:%M'), go=open(os.path.join(OUT, 'F13FRIC2_GO')).read().strip()[:300], gate_2R=g); json.dump(o, open(F2, 'w'), indent=1, ensure_ascii=False)
    print('gate 2R', g); print('NEXT:', 'e07_batch.py, replicate_agreement.py, verdict_chain.sh, then "final"' if g['ok'] else '作廢: restore the tracked result files, run nothing else')


def final():
    o = json.load(open(F2)) if os.path.exists(F2) else sys.exit('no f13fric2.json')
    if 'live' not in o: sys.exit('the live step was not made')
    if 'final' in o: sys.exit('the final step was already made (one read)')
    g = o['live']['gate_2R']; res = {}
    if g['ok']:
        comp = json.load(open(os.path.join(SPLIT, 'comp_by_design_merged.json'))); cb = json.load(open(os.path.join(OUT, 'f13fric2_before', 'comp_by_design_merged.json')))
        va = json.load(open(os.path.join(OUT, 'verdicts.json'))); cuf = json.load(open(os.path.join(OUT, 'compression_under_friction.json')))['designs']
        others = sorted(p for p in set(comp) | set(cb) if p not in DESIGNS and comp.get(p) != cb.get(p))
        for p in DESIGNS:
            c = comp[p]; fv = va.get(p) or {}
            res[p] = dict(class_before=cb[p]['class'], verdict=c['verdict'], cls=c['class'], reason=(c.get('reason') or '')[:400], left_open_list=c['verdict'] in ('fail', 'grey', 'pass'),
                          friction=dict(verdict=fv.get('verdict'), open_reason=fv.get('open_reason'), reasons=fv.get('reasons'),
                                        windows={w: dict(set=x.get('set'), eval_point=x.get('eval_point'), post=x.get('post_at_1p5Nm') if x.get('eval_point') == '1.5Nm' else x.get('post_at_rom'),
                                                         u_h=x.get('u_h_at_1p5Nm') if x.get('eval_point') == '1.5Nm' else x.get('u_h_at_rom'), small_step=bool(x.get('small_step'))) for w, x in (fv.get('windows') or {}).items()}),
                          compression_under_friction={k: (cuf.get(p) or {}).get(k) for k in ('holds', 'sustained_fric', 'peak_fric', 'errors')})
    n_left = sum(r['left_open_list'] for r in res.values()); v = study_verdict(g['ok'], n_left)
    o['final'] = dict(made=time.strftime('%Y-%m-%d %H:%M'), designs=res, n_left_open_list=n_left, verdict=v, merged_classes_of_other_designs_that_changed=(others if g['ok'] else None),
                      rule='通過 = at least 2 of 4 designs left the open list; 不通過 = 0 or 1; 作廢 = gate 2R failed')
    json.dump(o, open(F2, 'w'), indent=1, ensure_ascii=False); print('study verdict', v, '| left the open list', n_left, 'of 4')
    for p, r in res.items(): print(p, r['class_before'], '->', r['cls'], '| friction', r['friction']['verdict'], '| compression holds', r['compression_under_friction']['holds'])


def selftest():
    row = lambda s, d, w, **k: dict(set=s, design=d, case_dir=d, window=w, u_h_at_rom=0.3, tied_mu_squeeze=0.02, tied_slip_bound_mm=0.1, tied_translation_mm=0.05, tied_source='a', **k)
    old = [row('s1', 'p131', 'extension'), row('s1', 'p131', 'flexion'), row('s1', 'p048', 'extension'), row('s2', 'p010', 'flexion')]
    merge = dict(p131=dict(extension=dict(mu_squeeze=0.014, one_face_slip_bound_mm=0.147, cage_translation_tied_mm=[0.03, 0.04, 9.0], source='b')))
    up = dict(old[0], tied_mu_squeeze=0.014, tied_slip_bound_mm=0.147, tied_translation_mm=0.05, tied_source='b'); ref = [up] + old[1:]
    g = gate_r(ref, old, merge); ok = g['ok'] and len(g['rows_brought_up_to_date']) == 1 and g['rows_brought_up_to_date'][0]['fields'] == ['tied_mu_squeeze', 'tied_slip_bound_mm', 'tied_source']
    ok &= gate_r(old, old, merge)['ok'] and not gate_r([dict(up, u_h_at_rom=0.31)] + old[1:], old, merge)['ok']                # a friction field moved
    ok &= not gate_r([dict(up, tied_mu_squeeze=0.015)] + old[1:], old, merge)['ok'] and not gate_r(ref[:-1], old, merge)['ok']  # not the merge value; a row missing
    ok &= not gate_r(ref + [row('pilot_mu03GrN', 'p048', 'flexion')], old, merge)['ok']                                         # a new row = F13FRIC input got in
    live = ref + [row('pilot_mu03GrN', 'p048', 'flexion'), row('pilot_mu03Grdt', 'p003', 'extension')]; v = dict(p131=dict(verdict='pass'), p048=dict(verdict='open'), _meta=dict(a=1))
    ok &= gate_2r(ref, live, v, dict(v, p048=dict(verdict='pass'), _meta=dict(a=2)))['ok']                                      # only the four designs changed
    bad = [dict(r) for r in live]; bad[3]['u_h_at_rom'] = 0.3000001; b = gate_2r(ref, bad, v, v); ok &= (not b['ok']) and b['n_rows_that_differ'] == 1   # one other-design field, 1e-7
    ok &= not gate_2r(ref, live, v, dict(v, p131=dict(verdict='grey')))['ok'] and not gate_2r(ref, live[1:], v, v)['ok'] and not gate_2r(ref, live + [row('s9', 'p010', 'flexion')], v, v)['ok']
    ok &= not gate_2r(ref, [dict(live[0], tied_mu_squeeze=0.02)] + live[1:], v, v)['ok']                                        # the stale-reference case of the first read is caught, not excused
    ok &= [study_verdict(True, n) for n in range(5)] == ['不通過', '不通過', '通過', '通過', '通過'] and study_verdict(False, 4) == '作廢'
    print('f13fric2_read selftest', 'OK' if ok else 'FAIL'); return bool(ok)


if __name__ == '__main__':
    a = sys.argv[1:2]
    if a == ['--test']: sys.exit(0 if selftest() else 1)
    {'reference': reference, 'live': live, 'final': final}.get(a[0] if a else '', lambda: sys.exit(__doc__))()
