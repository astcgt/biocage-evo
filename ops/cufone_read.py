"""CUFONE read-out (pre-registration results/method/fric/CUFONE_PREREGISTRATION.md; platform pending item 90): the compression gate under real
friction answers 'not holding' when the sustained value or ONE available peak is over its limit. Two steps, each made once:
  reference   after a run of ops/verdict_chain.sh with the UNCHANGED programs: gate A (every design record of the three result files equals the
              committed file) and a copy of the three files to results/method/fric/cufone_ref/ (the reference 'today's inputs, old rule').
  final       after the program edit and ONE more run of ops/verdict_chain.sh: gate B (every design other than p027 equals the reference in
              the three files), the list of designs whose answer or class changed, the study verdict.
Verdict: 作廢 = a gate failed; 通過 = the gates are met, the only design whose 'holds' changed is p027 (None -> False) and its merged class is
DESIGN/compression-under-friction; 不通過 = the gates are met and p027 did not change in that way.
This program compares result files only; it reads no solver output.
usage: python3 ops/cufone_read.py reference|final|--test      -> results/method/fric/cufone.json
"""
import csv, io, json, os, shutil, subprocess, sys, time
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(E, 'results/method/fric'); F = os.path.join(OUT, 'cufone.json'); REF = os.path.join(OUT, 'cufone_ref')
FILES = ('results/method/fric/compression_under_friction.json', 'results/method/split/comp_by_design_merged.json', 'results/method/mu_req_field.csv')
TARGET = 'p027'; CLASS = 'DESIGN/compression-under-friction'


def records(name, text):
    """-> {design: record} of one of the three files (time stamps and summaries outside the design records are not compared)."""
    if name.endswith('.csv'): return {r['design']: r for r in csv.DictReader(io.StringIO(text))}
    o = json.loads(text); o = o['designs'] if name.endswith('compression_under_friction.json') else o
    return {k: v for k, v in o.items() if isinstance(v, dict) and not k.startswith('_')}


def differing(a, b):
    """-> sorted designs whose record differs between two {design: record} tables (a design in only one of them differs)."""
    return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))


def gate(tables_a, tables_b, allowed=()):
    """Every design outside `allowed` equal in every file. -> dict(ok, differ={file: [designs]})"""
    d = {n: differing(tables_a[n], tables_b[n]) for n in FILES}
    return dict(ok=not any(p not in allowed for v in d.values() for p in v), differ={n: v[:30] for n, v in d.items()}, n_records={n: len(tables_b[n]) for n in FILES})


def study_verdict(gate_a_ok, gate_b_ok, holds_changed, target_before, target_after, target_class):
    if not (gate_a_ok and gate_b_ok): return '作廢'
    return '通過' if (holds_changed == [TARGET] and target_before is None and target_after is False and target_class == CLASS) else '不通過'


def live(): return {n: records(n, open(os.path.join(E, n), encoding='utf-8').read()) for n in FILES}
def committed(): return {n: records(n, subprocess.run(['git', 'show', 'HEAD:' + n], cwd=E, capture_output=True, text=True, check=True).stdout) for n in FILES}
def stored(): return {n: records(n, open(os.path.join(REF, os.path.basename(n)), encoding='utf-8').read()) for n in FILES}


def reference():
    if os.path.exists(F) or os.path.exists(REF): sys.exit('cufone.json or cufone_ref exists: the reference step was already made (one read)')
    g = gate(committed(), live()); os.makedirs(REF)
    for n in FILES: shutil.copy2(os.path.join(E, n), os.path.join(REF, os.path.basename(n)))
    head = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=E, capture_output=True, text=True).stdout.strip()
    json.dump(dict(prereg='results/method/fric/CUFONE_PREREGISTRATION.md', reference=dict(made=time.strftime('%Y-%m-%d %H:%M'), committed_at=head, gate_A=g)), open(F, 'w'), indent=1, ensure_ascii=False)
    print('gate A', g); print('NEXT:', 'edit the program, commit, ONE chain run, then "final"' if g['ok'] else '作廢: the stored files are older than their inputs; find the cause, no program edit')


def final():
    o = json.load(open(F)) if os.path.exists(F) else sys.exit('no cufone.json: the reference step was not made')
    if 'final' in o: sys.exit('the final step was already made (one read)')
    if not o['reference']['gate_A']['ok']: sys.exit('gate A failed: no final read')
    a, b = stored(), live(); g = gate(a, b, allowed=(TARGET,)); cu = FILES[0]; cm = FILES[1]
    holds = sorted(p for p in set(a[cu]) | set(b[cu]) if (a[cu].get(p) or {}).get('holds') is not (b[cu].get(p) or {}).get('holds'))
    cls = {p: [(a[cm].get(p) or {}).get('class'), (b[cm].get(p) or {}).get('class')] for p in set(a[cm]) | set(b[cm]) if (a[cm].get(p) or {}).get('class') != (b[cm].get(p) or {}).get('class')}
    cnt = lambda t: {v: sum(1 for r in t[cm].values() if r.get('verdict') == v) for v in ('fail', 'grey', 'open', 'pass')}
    tb, ta = (a[cu].get(TARGET) or {}).get('holds'), (b[cu].get(TARGET) or {}).get('holds'); tc = (b[cm].get(TARGET) or {}).get('class')
    v = study_verdict(True, g['ok'], holds, tb, ta, tc)
    o['final'] = dict(made=time.strftime('%Y-%m-%d %H:%M'), gate_B=g, holds_changed=holds, classes_changed=cls, counts_before=cnt(a), counts_after=cnt(b),
                      target=dict(design=TARGET, holds_before=tb, holds_after=ta, record_after={k: (b[cu].get(TARGET) or {}).get(k) for k in ('sustained_fric', 'peak_fric', 'errors', 'friction_verdict')},
                                  class_before=(a[cm].get(TARGET) or {}).get('class'), class_after=tc, verdict_after=(b[cm].get(TARGET) or {}).get('verdict'), reason_after=((b[cm].get(TARGET) or {}).get('reason') or '')[:400]),
                      verdict=v, rule='作廢 = a gate failed; 通過 = only p027 changed its answer (None -> False) and its class is ' + CLASS + '; 不通過 = gates met, p027 not changed in that way')
    json.dump(o, open(F, 'w'), indent=1, ensure_ascii=False)
    print('gate B', g); print('holds changed', holds, '| classes changed', cls); print('study verdict', v)
    if not g['ok']: print('作廢: restore the result files and the program edit; no second read')


def selftest():
    cu, cm, mu = FILES
    A = {cu: dict(p027=dict(holds=None, s=0.17), p074=dict(holds=None, s=0.02), p036=dict(holds=True)), cm: dict(p027={'class': '[數值]/unstable-window', 'verdict': 'open'}, p036={'class': 'PASS', 'verdict': 'pass'}), mu: dict(p027=dict(design='p027', c='x'), p036=dict(design='p036', c='y'))}
    cp = lambda t: json.loads(json.dumps(t))
    assert gate(A, cp(A))['ok']
    B = cp(A); B[cu]['p027']['holds'] = False; B[cm]['p027'] = {'class': CLASS, 'verdict': 'fail'}; B[mu]['p027']['c'] = 'z'
    assert not gate(A, B)['ok'] and gate(A, B, allowed=(TARGET,))['ok']
    for f in FILES:                                                     # one other design changed, added or removed in any one file: gate B fails
        for how in ('change', 'add', 'drop'):
            C = cp(B)
            if how == 'change': C[f]['p036'] = dict(C[f]['p036'], extra=1)
            elif how == 'add': C[f]['p901'] = dict(design='p901')
            else: del C[f]['p036']
            assert not gate(A, C, allowed=(TARGET,))['ok'], (f, how)
    assert study_verdict(True, True, ['p027'], None, False, CLASS) == '通過'
    assert study_verdict(True, True, ['p027'], None, False, '[數值]/unstable-window') == '不通過'
    assert study_verdict(True, True, [], None, None, '[數值]/unstable-window') == '不通過'
    assert study_verdict(True, True, ['p027', 'p074'], None, False, CLASS) == '不通過'
    assert study_verdict(True, False, ['p027'], None, False, CLASS) == '作廢' and study_verdict(False, True, ['p027'], None, False, CLASS) == '作廢'
    assert records('x.csv', 'design,a\np1,2\n') == {'p1': {'design': 'p1', 'a': '2'}}
    assert records(cu, json.dumps(dict(time='t', designs=dict(p1=dict(holds=True))))) == {'p1': {'holds': True}}
    assert records(cm, json.dumps(dict(_meta=dict(t=1), p1={'class': 'PASS'}))) == {'p1': {'class': 'PASS'}}
    print('cufone_read self-test OK')


if __name__ == '__main__':
    {'reference': reference, 'final': final, '--test': selftest}[sys.argv[1]]()
