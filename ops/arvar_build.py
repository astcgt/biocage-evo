"""ARVAR (pre-registration results/method/fric/ARVAR_PREREGISTRATION.md; platform pending item 94, option A-2): insertion decks of the three pass-list
designs in the FACET VARIANT of ARDIAG trial C. Each deck = the stored MURAMPG case of the design + the registered change of the facet joint
(CHANGE below: facet cartilage E 30 MPa, facet contact pure penalty with one-way search; h14 options facet_E and facet_contact).
Gate 1 of the pre-registration = the assertions here + h24:
  (a) class pilot_arvar = class pilot_murampG + CHANGE = class pilot_ardiagC, and class pilot_arvarr is the same class;
  (b) the deck is byte-identical to the stored MURAMPG insertion deck of the design outside the two facet contact definitions and the facet
      cartilage material; inside them only the registered values differ (deck_gate of ops/ardiag_build.py, unchanged);
  (c) for p094 the deck is byte-identical to the deck that ARDIAG trial C launched (the variant is that model, not a new one);
  (d) h24 passes on the built case directory.
Existing build or run directories are left alone. Nothing is started.
usage (any directory): python3 ops/arvar_build.py          -> platform human_study/al_v2/pilot_arvar/<design>, <design>_params.json
       python3 ops/arvar_build.py record   -> results/method/fric/arvar_build.json: gate 1 looked at AGAIN on the built cases (classes, deck gate,
                                              sha256 of the decks, h24 still valid). It builds nothing and changes no case; exit 1 when a gate is not met.
       python3 ops/arvar_build.py --test
"""
import json, os, subprocess, sys, glob, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ardiag_build as AB
P = AB.P; A = 'human_study/al_v2/'; DESIGNS = ('p094', 'p110', 'p036')
ISET, WSET, STORED, PRIOR = 'pilot_arvar', 'pilot_arvarr', 'pilot_murampG', 'pilot_ardiagC'
CHANGE = dict(facet_contact={'laugon': 0, 'two_pass': 0}, facet_E=30.0)


def class_gate(CL):
    """[] when the settings classes are the registered ones; else the list of what is wrong. CL: the 'classes' of current_settings.json."""
    err = []; need = [A + s + '/' for s in (ISET, WSET, STORED, PRIOR)]
    miss = [k for k in need if k not in CL]
    if miss: return [f'settings class missing: {k}' for k in miss]
    ci, cw, base, prior = (CL[k] for k in need)
    if ci != cw: err.append('insertion class and window class differ')
    if ci != dict(base, **CHANGE): err.append('class pilot_arvar is not pilot_murampG + the registered change')
    if ci != prior: err.append('class pilot_arvar is not the class of ARDIAG trial C')
    return err


def selftest():
    ok = AB.TRIALS['C'] == CHANGE and AB.selftest()
    base = dict(mu=0.3, window_dt=0.025); var = dict(base, **CHANGE); k = lambda s: A + s + '/'
    good = {k(ISET): dict(var), k(WSET): dict(var), k(STORED): dict(base), k(PRIOR): dict(var)}
    ok &= class_gate(good) == [] and bool(class_gate({x: v for x, v in good.items() if x != k(WSET)}))
    ok &= bool(class_gate(dict(good, **{k(WSET): dict(var, window_dt=0.01)}))) and bool(class_gate(dict(good, **{k(ISET): dict(base), k(WSET): dict(base)})))
    ok &= bool(class_gate(dict(good, **{k(ISET): dict(var, facet_E=20.0), k(WSET): dict(var, facet_E=20.0)}))) and bool(class_gate(dict(good, **{k(PRIOR): dict(base, facet_E=30.0)})))
    print('arvar_build selftest', 'OK' if ok else 'FAIL'); return bool(ok)


def sha(f): return hashlib.sha256(open(f, 'rb').read()).hexdigest()


def record():
    """Gate 1 on the built cases, read only. -> (dict for results/method/fric/arvar_build.json, all gates met)."""
    import time, h24_preflight
    CL = json.load(open('human_study/current_settings.json'))['classes']; cerr = class_gate(CL)
    rec = dict(study='ARVAR', looked_at=time.strftime('%Y-%m-%d %H:%M:%S'), gate_a_classes=cerr or 'ok', settings_sha256=sha('human_study/current_settings.json'), designs={})
    good = not cerr
    for p in DESIGNS:
        out = A + f'{ISET}/{p}'; srcs = glob.glob(A + f'{STORED}/{p}_gpu*'); d = dict(case=out, built=os.path.exists(out + '/case.feb'), started=bool(glob.glob(out + '_gpu*')))
        if d['built'] and len(srcs) == 1:
            prm = json.load(open(out + '_params.json')); src = json.load(open(A + f'{STORED}/{p}_params.json'))
            d.update(source=srcs[0], params_differ_only_in=sorted(k for k in set(prm) | set(src) if prm.get(k) != src.get(k)),
                     gate_b_deck=AB.deck_gate(open(out + '/case.feb').read(), open(srcs[0] + '/case.feb').read(), CHANGE) or 'ok',
                     deck_sha256=sha(out + '/case.feb'), stored_official_deck_sha256=sha(srcs[0] + '/case.feb'), gate_d_h24_valid=bool(h24_preflight.valid(out)))
            ok = d['gate_b_deck'] == 'ok' and d['gate_d_h24_valid'] and set(d['params_differ_only_in']) <= set(CHANGE)
            if p == 'p094':
                pri = glob.glob(A + f'{PRIOR}/{p}_gpu*'); d['ardiag_C_deck_sha256'] = sha(pri[0] + '/case.feb') if len(pri) == 1 else None
                d['gate_c_same_deck_as_ardiag_C'] = d['ardiag_C_deck_sha256'] == d['deck_sha256']; ok = ok and d['gate_c_same_deck_as_ardiag_C']
        else: ok = False
        d['gate_1_met'] = bool(ok); good = good and ok; rec['designs'][p] = d
    rec['gate_1_met'] = bool(good); return rec, bool(good)


if __name__ == '__main__':
    if sys.argv[1:] == ['--test']: sys.exit(0 if selftest() else 1)
    if sys.argv[1:] not in ([], ['record']): sys.exit('arvar_build.py: unknown argument(s) %s; allowed: no argument (build), record, or --test' % sys.argv[1:])
    os.chdir(P); sys.path.insert(0, 'scripts/5_compute'); import h24_preflight
    if sys.argv[1:] == ['record']:
        rec, good = record(); f = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'results/method/fric/arvar_build.json')
        json.dump(rec, open(f, 'w'), indent=1); print(json.dumps({p: {k: v for k, v in d.items() if k.startswith('gate')} for p, d in rec['designs'].items()}), '| classes', rec['gate_a_classes'], '| gate 1 met', good)
        sys.exit(0 if good else 1)
    CL = json.load(open('human_study/current_settings.json'))['classes']; err = class_gate(CL)
    if err: sys.exit('arvar_build.py: gate 1 (a) not met, nothing built: ' + '; '.join(err))
    bad = 0
    for p in DESIGNS:
        srcs = glob.glob(A + f'{STORED}/{p}_gpu*'); assert len(srcs) == 1 and os.path.exists(srcs[0] + '/case.dmp'), (p, srcs)
        out = A + f'{ISET}/{p}'
        if os.path.exists(out) or glob.glob(out + '_gpu*'): print('exists', out); continue
        src = json.load(open(A + f'{STORED}/{p}_params.json')); old_text = open(srcs[0] + '/case.feb').read()
        prm = dict(src); prm.update(CHANGE)
        assert {k for k in set(prm) | set(src) if prm.get(k) != src.get(k)} <= set(CHANGE), p
        os.makedirs(A + ISET, exist_ok=True); json.dump(prm, open(out + '_params.json', 'w'), indent=1)
        subprocess.run([sys.executable, 'scripts/3_cage_case/h14_build_case.py', out + '_params.json', out], check=True, stdout=subprocess.DEVNULL)
        err = AB.deck_gate(open(out + '/case.feb').read(), old_text, CHANGE)
        if p == 'p094':                                  # gate (c): the same deck as the one ARDIAG trial C launched
            pri = glob.glob(A + f'{PRIOR}/{p}_gpu*')
            if len(pri) != 1: err.append(f'stored ARDIAG trial C run folder: {len(pri)} found (1 expected)')
            elif sha(out + '/case.feb') != sha(pri[0] + '/case.feb'): err.append('the deck is not byte-identical to the deck of ARDIAG trial C')
        r = h24_preflight.check(out); bad += bool(err) or not r['ok']
        print(p, 'from', srcs[0], '| deck gate', err or 'ok', '| h24', r['ok'], r['errors'][:2], flush=True)
    sys.exit(1 if bad else 0)
