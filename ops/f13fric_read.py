"""F13FRIC read-out (pre-registration results/method/fric/F13FRIC_PREREGISTRATION.md). Two steps, in this order:
  scan    after the lanes ended, BEFORE ops/fric_compare.py is rerun: run status per design and window, the list of small-step windows that
          ops/fric_compare.py may take (its own rule then decides: only where no production-step mu 0.3 window has an evaluation point), and a copy of
          verdicts.json, compare.json and the merged per-design records as they are now (the reference of gate 2 and of the class changes).
  final   after ops/fric_compare.py, e07_batch.py, replicate_agreement.py and ops/verdict_chain.sh: gate 2 (every row and verdict of the OTHER designs
          unchanged), the class of each of the four designs, the study verdict (通過 = at least 2 of 4 left the open list; 算不出 = no insertion
          reached its checkpoint; 作廢 = gate 2 failed).
This program reads run records and result files only; the evaluation point, the translations and the compression are read by the programs of the chain.
usage: python3 ops/f13fric_read.py scan|final        -> results/method/fric/f13fric.json
       python3 ops/f13fric_read.py reached <insertion run folder>     exit 0 only if the insertion reached its checkpoint (for a lane)
       python3 ops/f13fric_read.py --test
Correction 2026-12-23 (audit item D-20261223-71): "the insertion reached its t 3.5 checkpoint" is read from the insertion's own solver log
(normal end line, last converged time 3.5) together with the checkpoint file. The file alone is no proof: a segmented case writes case.dmp at
the end of every analysis step. The scan of 10:08 and the read of 10:24 were made with the old test and are not made again (the read is void).
"""
import json, os, re, sys, glob, shutil, time
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); P = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026')
R = os.path.join(P, 'human_study/al_v2'); OUT = os.path.join(E, 'results/method/fric'); SPLIT = os.path.join(E, 'results/method/split')
DESIGNS = ('p048', 'p115', 'p003', 'p027'); WINDOWS = ('extension', 'flexion'); F = os.path.join(OUT, 'f13fric.json'); BEFORE = os.path.join(OUT, 'f13fric_before')
KEEP = (('verdicts.json', OUT), ('compare.json', OUT), ('comp_by_design_merged.json', SPLIT))
T_CKPT = 3.5                                   # end time of the process-G insertion (the checkpoint the windows start from)


def insertion_end(run_dir):
    """-> dict(normal, t_last, reached) from the insertion's own solver log (case.log by name, not the first *.log) and its checkpoint file."""
    lg = os.path.join(run_dir, 'case.log') if run_dir else None
    if not (lg and os.path.isfile(lg)): return dict(normal=False, t_last=None, reached=False)
    txt = open(lg, errors='ignore').read(); conv = re.findall(r'converged at time : ([0-9.eE+-]+)', txt)
    t_last = float(conv[-1]) if conv else None; normal = 'N O R M A L   T E R M I N A T I O N' in txt[-4000:]
    return dict(normal=normal, t_last=t_last, reached=bool(normal and t_last is not None and abs(t_last - T_CKPT) < 1e-6 and os.path.isfile(os.path.join(run_dir, 'case.dmp'))))


def window_status(case, w):
    """-> dict(state, xplt): state = absent / never started / interrupted / time cap / normal / error (the records ops/f13fric_lane.sh leaves)."""
    sfx = '' if w == 'extension' else '_' + w; res = os.path.join(case, f'resources{sfx}.json')
    if not os.path.isdir(case): return dict(state='absent', xplt=False)
    xplt = os.path.exists(os.path.join(case, 'w_' + w, 'case.xplt'))
    if os.path.exists(os.path.join(case, 'TIME_CAP_' + w)): return dict(state='time cap', xplt=xplt)
    if os.path.exists(res): return dict(state='normal' if json.load(open(res)).get('normal') else 'error', xplt=xplt)
    if os.path.exists(os.path.join(case, 'started_at' + sfx)): return dict(state='interrupted', xplt=xplt)
    return dict(state='never started', xplt=xplt)


def scan():
    if os.path.exists(BEFORE): sys.exit('f13fric_before exists: the scan was already made (one read; remove nothing, run "final")')
    des = {}
    for p in DESIGNS:
        ins = sorted(glob.glob(os.path.join(R, 'pilot_mu03G', p + '_gpu*')))
        e = insertion_end(ins[0] if ins else None)
        d = dict(insertion=dict(run_dir=os.path.relpath(ins[0], R) if ins else None, normal=e['normal'], t_last=e['t_last'], checkpoint=e['reached']), windows={})
        for w in WINDOWS:
            d['windows'][w] = dict(full_newton=window_status(os.path.join(R, 'pilot_mu03GrN', p), w), small_step=window_status(os.path.join(R, 'pilot_mu03Grdt', p), w))
        des[p] = d
    small = [dict(design=p, window=w) for p in DESIGNS for w in WINDOWS
             if des[p]['windows'][w]['small_step']['xplt'] and des[p]['windows'][w]['small_step']['state'] in ('normal', 'error', 'time cap')
             and des[p]['windows'][w]['full_newton']['state'] in ('error', 'time cap')]          # the lane starts a small-step window only after such an end
    os.makedirs(BEFORE)
    for n, d in KEEP: shutil.copy2(os.path.join(d, n), os.path.join(BEFORE, n))
    json.dump(dict(prereg='results/method/fric/F13FRIC_PREREGISTRATION.md', scanned=time.strftime('%Y-%m-%d %H:%M'), designs=des, small_step_windows=small), open(F, 'w'), indent=1, ensure_ascii=False)
    for p in DESIGNS: print(p, 'insertion', des[p]['insertion'], {w: (x['full_newton']['state'], x['small_step']['state']) for w, x in des[p]['windows'].items()})
    print('small-step windows offered to fric_compare:', small)


def final():
    o = json.load(open(F)); des = o['designs']
    if 'verdict' in o: sys.exit('f13fric.json holds a study verdict: the read was already made (one read; a second read needs a new registration)')
    b = {n: json.load(open(os.path.join(BEFORE, n))) for n, _ in KEEP}; a = {n: json.load(open(os.path.join(d, n))) for n, d in KEEP}
    key = lambda r: (r['set'], r['design'], r.get('case_dir'), r['window'])
    rb = {key(r): r for r in b['compare.json'] if r['design'] not in DESIGNS}; ra = {key(r): r for r in a['compare.json'] if r['design'] not in DESIGNS}
    row_diff = sorted(' '.join(map(str, k)) for k in set(rb) | set(ra) if rb.get(k) != ra.get(k))
    vb, va = b['verdicts.json'], a['verdicts.json']
    v_diff = sorted(p for p in (set(vb) | set(va)) - set(DESIGNS) - {'_meta'} if vb.get(p) != va.get(p))
    gate2 = dict(ok=not row_diff and not v_diff, rows_other_designs=len(ra), rows_that_differ=row_diff[:20], verdicts_that_differ=v_diff[:20])
    comp = a['comp_by_design_merged.json']; cb = b['comp_by_design_merged.json']
    cuf = json.load(open(os.path.join(OUT, 'compression_under_friction.json')))['designs']
    for p in DESIGNS:
        c = comp[p]; fv = va.get(p) or {}
        des[p]['result'] = dict(class_before=cb[p]['class'], verdict=c['verdict'], cls=c['class'], reason=(c.get('reason') or '')[:400],
                                friction=dict(verdict=fv.get('verdict'), open_reason=fv.get('open_reason'), reasons=fv.get('reasons'),
                                              windows={w: dict(set=x.get('set'), eval_point=x.get('eval_point'), post=x.get('post_at_1p5Nm') if x.get('eval_point') == '1.5Nm' else x.get('post_at_rom'),
                                                               u_h=x.get('u_h_at_1p5Nm') if x.get('eval_point') == '1.5Nm' else x.get('u_h_at_rom'), small_step=bool(x.get('small_step'))) for w, x in (fv.get('windows') or {}).items()}),
                                compression_under_friction={k: (cuf.get(p) or {}).get(k) for k in ('holds', 'sustained_fric', 'peak_fric', 'errors')},
                                left_open_list=c['verdict'] in ('fail', 'grey', 'pass'))
    n_left = sum(des[p]['result']['left_open_list'] for p in DESIGNS); n_ckpt = sum(des[p]['insertion']['checkpoint'] for p in DESIGNS)
    verdict = '作廢' if not gate2['ok'] else ('算不出' if n_ckpt == 0 else ('通過' if n_left >= 2 else '不通過'))
    o.update(gate2=gate2, n_left_open_list=n_left, n_insertion_checkpoint=n_ckpt, verdict=verdict, read=time.strftime('%Y-%m-%d %H:%M'), rule='通過 = at least 2 of 4 designs left the open list; 算不出 = no insertion checkpoint; 作廢 = gate 2 failed')
    json.dump(o, open(F, 'w'), indent=1, ensure_ascii=False)
    print('gate 2', gate2); print('study verdict', verdict, '| left the open list', n_left, 'of 4 | insertion checkpoints', n_ckpt)
    for p in DESIGNS: print(p, des[p]['result']['class_before'], '->', des[p]['result']['cls'], '| friction', des[p]['result']['friction']['verdict'], '| compression holds', des[p]['result']['compression_under_friction']['holds'])


def selftest():
    import tempfile
    def mk(d, log, dmp=True):
        os.makedirs(d)
        if log is not None: open(os.path.join(d, 'case.log'), 'w').write(log)
        if dmp: open(os.path.join(d, 'case.dmp'), 'w').write('x')
        return d
    END = '\n N O R M A L   T E R M I N A T I O N\n'; C = '------- converged at time : %s\n'
    with tempfile.TemporaryDirectory() as t:
        assert insertion_end(mk(t + '/a', C % 3.4 + C % 3.5 + END))['reached']
        assert not insertion_end(mk(t + '/b', C % 3.4 + C % 3.5 + END, dmp=False))['reached']                 # normal end, no checkpoint file
        assert not insertion_end(mk(t + '/c', C % 2.5 + C % 3.1 + '\n E R R O R   T E R M I N A T I O N\n'))['reached']   # checkpoint of an earlier step, error end
        assert not insertion_end(mk(t + '/d', C % 2.5 + C % 3.1))['reached']                                    # checkpoint of an earlier step, run stopped
        assert not insertion_end(mk(t + '/e', C % 2.5 + END))['reached']                                        # normal end at another time
        assert not insertion_end(mk(t + '/f', None))['reached'] and not insertion_end(None)['reached']
        open(t + '/a/stderr.log', 'w').write('a line with no end mark\n'); assert insertion_end(t + '/a')['normal']          # another *.log beside it does not matter
    print('f13fric_read self-test OK')


if __name__ == '__main__':
    if sys.argv[1] == '--test': selftest()
    elif sys.argv[1] == 'reached': e = insertion_end(sys.argv[2]); print(e); sys.exit(0 if e['reached'] else 1)
    else: {'scan': scan, 'final': final}[sys.argv[1]]()
