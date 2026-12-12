"""Per-design slip-out sheet (PI 2026-12-13: slip-out is the first question of the platform).

One row per design, compiled from read-outs that already exist (nothing is recomputed from solver output, no verdict is changed):
  screening tier   tied required friction coefficient per motion (results/method/mu_req_field.csv; e03 mu_squeeze) and the governing motion
  fine tier        real-friction run at mu 0.3 (results/method/fric/verdicts.json): posterior translation, direction, verdict, and the change against mu 0.35
  direct test      friction ramp test MURAMP (results/method/muramp/summary.json, when present): onset coefficient per motion, direction
  repeated motion  8-cycle runs CYC8M03 / CYC8DT (results/method/e10/cyc8m03_summary.json, cyc8dt_summary.json): extension-peak posterior translation per cycle,
                   rate at the end, first cycle over each limit, constant-rate forecast (pre-registration results/method/slipout/SLIPSHEET_PREREGISTRATION.md)
  observation tags rule-based descriptions of the numbers (not verified mechanisms)
  computability    which tier has a read-out for the design, and why not
usage: python ops/slipout_sheet.py           -> results/method/slipout/slipout_sheet.json + .csv + forecast_holdout.json
       python ops/slipout_sheet.py --test
"""
import os, sys, json, csv, time
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(E, 'results/method/slipout')
WIN = ('flexion', 'extension', 'LB_right', 'LB_left', 'AR_left', 'AR_right')
POST_LIM, ANY_LIM, U_READ, NOISE_CYC = 0.55, 1.0, 0.031, 0.03


def fnum(x):
    try: return float(x)
    except (TypeError, ValueError): return None


def cycle_block(v, complete, state, source):
    """Repeated-motion read-out from the extension-peak posterior translations v (mm, one per completed cycle)."""
    out = dict(source=source, complete=bool(complete), state=state, cycles_read=len(v), peak_posterior_mm=[round(a, 4) for a in v])
    if len(v) < 2: return out
    ch = [b - a for a, b in zip(v, v[1:])]
    out.update(changes_mm=[round(a, 4) for a in ch], total_change_mm=round(v[-1] - v[0], 4), largest_step_mm=round(max(ch, key=abs), 4),
               same_sign=bool(all(c > 0 for c in ch) or all(c < 0 for c in ch)), direction=('posterior' if v[-1] > v[0] else 'anterior'),
               first_cycle_over_0p55=next((i + 1 for i, a in enumerate(v) if a > POST_LIM), None), first_cycle_over_1p0=next((i + 1 for i, a in enumerate(v) if abs(a) > ANY_LIM), None))
    if len(ch) >= 3:
        rate = sum(ch[-3:]) / 3.0; out['rate_last3_mm_per_cycle'] = round(rate, 4)
        out['forecast'] = forecast(v, rate)
    return out


def forecast(v, rate):
    """Constant-rate forecast from the last read cycle (pre-registered rule): the rate of the last three changes is assumed to continue.
    cycles_to_X = additional cycles until the extension-peak posterior translation passes X; None when the rate does not move toward X or |rate| < noise / 3 per cycle."""
    f = dict(rule='constant rate = mean of the last three cycle-to-cycle changes', rate_mm_per_cycle=round(rate, 4), resolvable=bool(abs(rate) >= NOISE_CYC / 3.0))
    for name, lim in (('0p55', POST_LIM), ('1p0', ANY_LIM)):
        if v[-1] > lim: f['cycles_to_' + name] = 0
        elif rate > 0 and f['resolvable']: f['cycles_to_' + name] = int(-(-(lim - v[-1]) // rate))
        else: f['cycles_to_' + name] = None
    return f


def holdout(v):
    """Hold-out check of the forecast rule on a complete 8-cycle series: rate from cycles 2-5 (changes 2..4), predicted cycle-8 value against the read one."""
    ch = [b - a for a, b in zip(v[:5], v[1:5])]; rate = sum(ch[-3:]) / 3.0; pred = v[4] + 3 * rate
    return dict(rate_from_cycles_2_to_5=round(rate, 4), predicted_cycle8_mm=round(pred, 4), read_cycle8_mm=round(v[7], 4), error_mm=round(pred - v[7], 4))


def tags(row):
    t = []
    s = row['screening']
    if s.get('governing_motion'): t.append('screening: ' + ('lateral bending' if s['governing_motion'].startswith('LB') else ('axial rotation' if s['governing_motion'].startswith('AR') else s['governing_motion'])) + ' needs the most friction')
    f = row['friction_mu03']
    sens = [w for w, x in (f.get('windows') or {}).items() if x.get('change_vs_mu035_mm') is not None and abs(x['change_vs_mu035_mm']) > U_READ]
    ins = [w for w, x in (f.get('windows') or {}).items() if x.get('change_vs_mu035_mm') is not None and abs(x['change_vs_mu035_mm']) <= U_READ]
    if sens: t.append('translation changes with the coefficient between 0.30 and 0.35 (' + ', '.join(sens) + '): partial slip likely')
    if ins and not sens: t.append('translation does not change between 0.30 and 0.35: not friction-limited at this level (elastic / rocking motion likely)')
    fx = (f.get('windows') or {}).get('flexion') or {}
    if fx.get('u_h_at_rom_mm') is not None and fx['u_h_at_rom_mm'] > ANY_LIM: t.append('flexion: in-plane translation over 1.0 mm at the intact range of motion')
    c = row['repeated_motion']
    if c.get('changes_mm'):
        if c.get('same_sign') and abs(c['total_change_mm']) >= 0.1: t.append(f"repeated motion: walks {c['direction']} every cycle (total {c['total_change_mm']:+.2f} mm in {c['cycles_read']} cycles)")
        if abs(c['largest_step_mm']) >= 0.3: t.append(f"repeated motion: one cycle moved {c['largest_step_mm']:+.2f} mm (sudden step)")
    return t


def build():
    R = {r['design']: r for r in csv.DictReader(open(os.path.join(E, 'results/method/mu_req_field.csv')))}
    V = {k: v for k, v in json.load(open(os.path.join(E, 'results/method/fric/verdicts.json'))).items() if not k.startswith('_')}
    C8 = json.load(open(os.path.join(E, 'results/method/e10/cyc8m03_summary.json')))['designs']
    fdt = os.path.join(E, 'results/method/e10/cyc8dt_summary.json'); CDT = json.load(open(fdt))['designs'] if os.path.exists(fdt) else {}
    fmr = os.path.join(E, 'results/method/muramp/summary.json'); MR = {}
    for r in (json.load(open(fmr))['rows'] if os.path.exists(fmr) else []):
        if r['set'] == 'pilot_murampr': MR.setdefault(r['design'], {})[r['window']] = r
    rows, ho = [], {}
    for p in sorted(R):
        r = R[p]; mu = {w: fnum(r.get('mu_req_' + w)) for w in WIN}
        scr = dict(available=bool(r['mu_req_max']), mu_req_per_motion=mu, mu_req_max=fnum(r['mu_req_max']), governing_motion=r['governing_window'] or None,
                   lower_bound=(r.get('lower_bound') in ('True', 'true', '1')), reason_none=r.get('no_mu_req_reason') or None, tied_class=r['verdict_class'])
        fv = V.get(p); fr = dict(available=bool(fv), verdict=(fv or {}).get('verdict'), insertion_process=('process G' if 'G' in ((fv or {}).get('insertion_process') or '')[:12] else 'production') if fv else None, windows={})
        for w, x in ((fv or {}).get('windows') or {}).items():
            ev = x.get('eval_point'); post = x.get('post_at_rom') if ev == 'ROM' else x.get('post_at_1p5Nm'); m35 = (x.get('mu035') or {})
            same = m35.get('eval_point') == ev and m35.get('posterior_mm') is not None and post is not None and x.get('mu') == 0.3
            fr['windows'][w] = dict(usable=bool(x.get('usable')), eval_point=ev, posterior_mm=post, direction=(None if post is None else ('posterior' if post > 0 else 'anterior')),
                                    u_h_at_rom_mm=x.get('u_h_at_rom'), mu=x.get('mu'), change_vs_mu035_mm=(round(post - m35['posterior_mm'], 4) if same else None), fallback=x.get('fallback'))
        mr = MR.get(p, {}); res = {w: x for w, x in mr.items() if x.get('resolved')}
        direct = dict(available=bool(mr), per_motion={w: dict(status=x['status'], mu_onset=x.get('mu_onset'), onset_axis=x.get('onset_axis'), mu_limit=x.get('mu_limit'), mu_end=x.get('mu_end')) for w, x in mr.items()})
        if mr and len(res) == len(WIN):
            on = {w: (x.get('mu_onset') or 0.0) for w, x in res.items()}; g = max(on, key=on.get); direct.update(mu_onset_max=on[g], governing_motion=g, all_six_resolved=True)
        src, c = (('CYC8DT (window step 0.005)', CDT[p]) if p in CDT and CDT[p].get('complete') else (('CYC8M03', C8[p]) if p in C8 else (None, None)))
        cyc = cycle_block(c.get('peak_posterior_mm') or [], c.get('complete'), c.get('state'), src) if c else dict(source=None, complete=False, reason='no repeated-motion run (only designs that passed the single motion were run)')
        if c and c.get('complete') and len(c.get('peak_posterior_mm') or []) == 8: ho[p] = dict(source=src, state=c.get('state'), **holdout(c['peak_posterior_mm']))
        best = (dict(value=direct['mu_onset_max'], basis='direct (friction ramp test, six motions resolved)', governing_motion=direct['governing_motion']) if direct.get('all_six_resolved')
                else (dict(value=scr['mu_req_max'], basis='screening (tied estimate' + (', lower bound' if scr['lower_bound'] else '') + ')', governing_motion=scr['governing_motion']) if scr['available']
                      else dict(value=None, basis='none: ' + (scr['reason_none'] or 'no read-out'), governing_motion=None)))
        row = dict(design=p, family=r.get('family'), d_mm=fnum(r.get('d_mm')), E_soft=fnum(r.get('hp_E_soft')), E_hard=fnum(r.get('hp_E_hard')), theta=fnum(r.get('hp_theta')),
                   min_friction_coefficient=best, screening=scr, friction_mu03=fr, direct_test=direct, repeated_motion=cyc,
                   computability=dict(screening=scr['available'], friction_single_motion=bool(fv and fv.get('verdict') != 'open'), direct_test=bool(direct.get('all_six_resolved')), repeated_motion=bool(cyc.get('complete'))))
        row['observation_tags'] = tags(row); rows.append(row)
    return rows, ho


def selftest():
    b = cycle_block([0.50, 0.52, 0.54, 0.56, 0.58, 0.60, 0.62, 0.64], True, 'steady', 'x'); f = b['forecast']
    ok = b['first_cycle_over_0p55'] == 4 and b['same_sign'] and abs(b['rate_last3_mm_per_cycle'] - 0.02) < 1e-9 and f['cycles_to_0p55'] == 0 and f['cycles_to_1p0'] == 18
    b2 = cycle_block([0.30, 0.28, 0.27, 0.26, 0.25, 0.24, 0.23, 0.22], True, 'steady', 'x'); ok &= b2['direction'] == 'anterior' and b2['forecast']['cycles_to_0p55'] is None
    h = holdout([0.5, 0.52, 0.54, 0.56, 0.58, 0.60, 0.62, 0.64]); ok &= abs(h['error_mm']) < 1e-9
    b3 = cycle_block([0.2, 0.2004, 0.2008, 0.2012, 0.2016], False, None, 'x'); ok &= b3['forecast']['resolvable'] is False and b3['forecast']['cycles_to_1p0'] is None
    print('slipout_sheet selftest', 'OK' if ok else 'FAIL'); return bool(ok)


if __name__ == '__main__':
    if '--test' in sys.argv: sys.exit(0 if selftest() else 1)
    os.makedirs(OUT, exist_ok=True); rows, ho = build()
    meta = dict(generated=time.strftime('%Y-%m-%d %H:%M'), n=len(rows), limits=dict(posterior_mm=POST_LIM, any_direction_mm=ANY_LIM, read_out_uncertainty_mm=U_READ),
                note='Compiled from existing read-outs; verdict files are not changed. mu 0.3 is the adopted coefficient (no bench value for PLCL on bone). observation_tags describe the numbers; they are not verified mechanisms.',
                counts=dict(screening=sum(r['computability']['screening'] for r in rows), friction_single_motion=sum(r['computability']['friction_single_motion'] for r in rows),
                            direct_test=sum(r['computability']['direct_test'] for r in rows), repeated_motion=sum(r['computability']['repeated_motion'] for r in rows)))
    json.dump(dict(_meta=meta, rows=rows), open(os.path.join(OUT, 'slipout_sheet.json'), 'w'), indent=1, ensure_ascii=False)
    err = [abs(x['error_mm']) for x in ho.values()]
    json.dump(dict(rule='rate = mean of the changes between cycles 2-5; predicted cycle 8 = cycle 5 + 3 x rate', designs=ho, n=len(ho), n_within_0p06=sum(e <= 0.06 for e in err),
                   max_abs_error_mm=max(err, default=None)), open(os.path.join(OUT, 'forecast_holdout.json'), 'w'), indent=1)
    with open(os.path.join(OUT, 'slipout_sheet.csv'), 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['design', 'family', 'd_mm', 'min_mu', 'min_mu_basis', 'governing_motion', 'fric03_verdict', 'ext_posterior_mm', 'flex_posterior_mm', 'ext_change_vs_035_mm',
                                       'cyc_source', 'cyc_complete', 'cyc_state', 'cyc1_mm', 'cyc_last_mm', 'cyc_rate_mm_per_cycle', 'cyc_direction', 'first_cycle_over_1mm', 'forecast_cycles_to_1mm', 'tags'])
        for r in rows:
            fw = r['friction_mu03']['windows']; c = r['repeated_motion']; v = c.get('peak_posterior_mm') or []
            w.writerow([r['design'], r['family'], r['d_mm'], r['min_friction_coefficient']['value'], r['min_friction_coefficient']['basis'], r['min_friction_coefficient']['governing_motion'], r['friction_mu03']['verdict'],
                        (fw.get('extension') or {}).get('posterior_mm'), (fw.get('flexion') or {}).get('posterior_mm'), (fw.get('extension') or {}).get('change_vs_mu035_mm'),
                        c.get('source'), c.get('complete'), c.get('state'), v[0] if v else None, v[-1] if v else None, c.get('rate_last3_mm_per_cycle'), c.get('direction'), c.get('first_cycle_over_1p0'),
                        (c.get('forecast') or {}).get('cycles_to_1p0'), ' | '.join(r['observation_tags'])])
    print(json.dumps(meta['counts']), 'hold-out n', len(ho))
