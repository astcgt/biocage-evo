"""Apply the pre-registered MURAMP rule (results/method/fric/MURAMP_PREREGISTRATION.md, section 讀數 and 閘門) to the read-out.

Input : results/method/muramp/summary.json (ops/muramp_read.py --set pilot_murampr pilot_murampSr)
        results/method/muramp/tied_prediction.json (frozen before the runs)
Output: results/method/muramp/rule.json

Rules as written in the pre-registration:
  resolved window = status 'onset' or 'no_onset_to_end'; main set pilot_murampr only (the slow set is the rate control)
  gate 4          = a window whose drive angle changes during the hold by more than 1 % of its target is not counted
  gate 3          = all 36 main windows 'no_onset_to_end' -> study void
  H1              = agree if |mu_onset - mu_req| <= 0.03 (onset) or mu_req <= 0.06 (no onset to the end);
                    fewer than 12 resolved windows -> 無法判定; agree share >= 2/3 -> 維持, else 撤回
  H2              = designs with all six windows resolved; governing window = the one with the largest mu_onset
                    (a no-onset window counts as below 0.03); fewer than 3 such designs -> 無法判定; LB share >= 2/3 -> 維持, else 撤回
  rate control    = p062 extension and LB_right, |mu_onset fast - mu_onset slow| <= 0.02 -> rate-independent; above -> note and H1 無法判定
                    (a pair with an unresolved side is reported as not computable; the rule names no outcome for that case)
"""
import os, json
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = os.path.join(E, 'results/method/muramp')
TOL, NO_ONSET_MAX, MIN_RES, SHARE, RATE_TOL, DRIFT = 0.03, 0.06, 12, 2 / 3, 0.02, 0.01
WINDOWS = ['flexion', 'extension', 'LB_left', 'LB_right', 'AR_left', 'AR_right']


def main():
    rows = json.load(open(os.path.join(D, 'summary.json')))['rows']
    pred = json.load(open(os.path.join(D, 'tied_prediction.json')))['designs']
    main_rows = [r for r in rows if r['set'] == 'pilot_murampr']
    slow = {(r['design'], r['window']): r for r in rows if r['set'] == 'pilot_murampSr'}
    out = dict(n_main_windows=len(main_rows), windows=[], excluded_gate4=[])
    res = []
    for r in main_rows:
        req = pred[r['design']]['mu_req'][r['window']]
        w = dict(design=r['design'], window=r['window'], status=r['status'], mu_onset=r.get('mu_onset'), mu_req=req,
                 onset_axis=r.get('onset_axis'), mu_limit=r.get('mu_limit'), mu_end=r.get('mu_end'), t_end=r.get('t_end'))
        drift = r.get('theta_drift_rad'); tgt = r.get('theta_target_rad')
        if r.get('resolved') and drift is not None and tgt and abs(drift) > DRIFT * abs(tgt):
            out['excluded_gate4'].append(w); continue
        if r.get('resolved'):
            w['agree'] = bool(abs(r['mu_onset'] - req) <= TOL) if r['status'] == 'onset' else bool(req <= NO_ONSET_MAX)
            w['diff'] = None if r['status'] != 'onset' else r['mu_onset'] - req
            res.append(w)
        out['windows'].append(w)
    out['gate3_void'] = bool(main_rows) and all(r['status'] == 'no_onset_to_end' for r in main_rows)
    n_res = len(res); n_ag = sum(w['agree'] for w in res)
    # rate control
    rate = []
    for win in ('extension', 'LB_right'):
        f = next((r for r in main_rows if r['design'] == 'p062' and r['window'] == win), None); s = slow.get(('p062', win))
        ok = f and s and f['status'] == 'onset' and s['status'] == 'onset'
        rate.append(dict(window=win, fast=f and f['status'], slow=s and s['status'], mu_fast=f and f.get('mu_onset'), mu_slow=s and s.get('mu_onset'),
                         slow_mu_end=s and s.get('mu_end'), diff=(f['mu_onset'] - s['mu_onset']) if ok else None,
                         within=(abs(f['mu_onset'] - s['mu_onset']) <= RATE_TOL) if ok else None))
    rate_exceeded = any(x['within'] is False for x in rate)
    if out['gate3_void']: h1 = '作廢'
    elif n_res < MIN_RES: h1 = '無法判定'
    elif rate_exceeded: h1 = '無法判定'
    else: h1 = '維持' if n_ag >= SHARE * n_res else '撤回'
    out['H1'] = dict(verdict=h1, resolved=n_res, agree=n_ag, share=(n_ag / n_res) if n_res else None,
                     by_window={win: dict(resolved=sum(w['window'] == win for w in res), agree=sum(w['window'] == win and w['agree'] for w in res)) for win in WINDOWS})
    # H2
    full = []
    for d in sorted(pred):
        ws = [w for w in res if w['design'] == d]
        if len(ws) == 6:
            g = max(ws, key=lambda w: w['mu_onset'] if w['status'] == 'onset' else 0.0); full.append(dict(design=d, governing=g['window'], mu_onset=g['mu_onset']))
    n_lb = sum(f['governing'].startswith('LB') for f in full)
    out['H2'] = dict(verdict='無法判定' if len(full) < 3 else ('維持' if n_lb >= SHARE * len(full) else '撤回'), designs_all_six=full, lb_governing=n_lb)
    # per-design largest onset among resolved windows (not the pre-registered design value, which needs all six)
    out['largest_resolved_onset_by_design'] = {d: max(((w['mu_onset'], w['window']) for w in res if w['design'] == d and w['status'] == 'onset'), default=None) for d in sorted(pred)}
    out['unresolved_by_window'] = {win: sum(w['window'] == win and 'agree' not in w for w in out['windows']) for win in WINDOWS}
    out['rate_control'] = dict(pairs=rate, exceeded=rate_exceeded)
    json.dump(out, open(os.path.join(D, 'rule.json'), 'w'), indent=1, ensure_ascii=False)
    print(json.dumps(dict(H1=out['H1'], H2=dict(verdict=out['H2']['verdict'], n=len(full)), gate3_void=out['gate3_void'], excluded_gate4=len(out['excluded_gate4']),
                          rate=rate, largest=out['largest_resolved_onset_by_design'], unresolved=out['unresolved_by_window']), ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
