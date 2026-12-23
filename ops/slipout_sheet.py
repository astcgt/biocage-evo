"""Per-design slip-out sheet (PI 2026-12-13: slip-out is the first question of the platform).

One row per design, compiled from read-outs that already exist (nothing is recomputed from solver output, no verdict is changed):
  screening tier   tied required friction coefficient per motion (results/method/mu_req_field.csv; e03 mu_squeeze) and the governing motion
  fine tier        real-friction run at mu 0.3 (results/method/fric/verdicts.json): posterior translation, direction, verdict, and the change against mu 0.35
  direct test      friction ramp test MURAMP (results/method/muramp/summary.json, when present): onset coefficient per motion, direction
                   and, for the process-G pass-list designs, the study MURAMPG (murampg.json + its window files; 2026-12-24)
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
        # 2026-12-13 hold-out result (SLIPSHEET_CONCLUSION_AUDIT.md: 5 of 9 within 0.06 mm -> the forecast rule is withdrawn as a general rule): the constant-rate
        # forecast is listed only for a series whose changes are all small (<= 2 x read-out noise), and it is marked as an unverified extrapolation
        if max(abs(c) for c in ch) <= 2 * NOISE_CYC: out['forecast'] = dict(forecast(v, rate), reliability='unverified extrapolation beyond 8 cycles; the hold-out check passed only for series with small changes')
        else: out['forecast'] = dict(withheld='a cycle-to-cycle change above 0.06 mm: the constant-rate rule missed cycle 8 by 0.24 to 2.2 mm on such series (hold-out check)')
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
    if s.get('governing_motion'):
        mname = 'lateral bending' if s['governing_motion'].startswith('LB') else ('axial rotation' if s['governing_motion'].startswith('AR') else s['governing_motion'])
        # 2026-12-15 (QA D-20261214-45): where the friction ramp test measured an onset above the tied value, the tied ranking names no governing motion
        # pending item 64 甲' (2026-12-15): the tied value ranks designs and motions; it is not the minimum friction coefficient and names no governing motion
        t.append('screening ranks ' + mname + ' highest (ranking only' + ('; the friction ramp test measured onset above the tied value' if (row.get('screening_rank') or {}).get('below_direct_lower_bound') else '') + ')')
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



def hypotheses(row):
    """2026-12-14 (PI 2026-12-13: 'which motion causes it, likely mechanism, how to change the design'): rule-based HYPOTHESES from the numbers of the row
    and the correlations of docs/DESIGN_PRINCIPLES.md (same distraction height; correlations, not causes). Nothing here was verified by simulating a redesign."""
    mech, red = [], []
    s, f, c = row['screening'], row['friction_mu03'], row['repeated_motion']
    g = (row['min_friction_coefficient'] or {}).get('governing_motion') or ''      # pending item 64 甲': only the friction ramp test (six motions) names it
    if not g and s.get('available'):
        red.append('raise the distraction height (rank correlation with the tied ranking value -0.99 inside a family; a ranking statement, not a friction coefficient)')
    if (row.get('direct_test') or {}).get('available') and not (row.get('direct_test') or {}).get('all_six_resolved'):
        # audit 2026-12-14d D-20261214-45: the friction ramp test (MURAMP) retracted the tied value as the onset coefficient and could not decide the
        # governing motion (H2 無法判定) -> no governing-motion hypothesis for these designs
        g = ''; mech.append('governing motion not stated: the friction ramp test could not decide it (axial-rotation windows unresolved) and the tied governing motion is not used')
    ext = ((f.get('windows') or {}).get('extension') or {}); post = ext.get('posterior_mm')
    if g.startswith('LB'):
        mech.append('lateral bending needs the most friction: the bending moment tilts C3 sideways and the cage faces must carry the in-plane shear by friction')
        red.append('raise the distraction height (rank correlation with the required coefficient -0.99 inside a family; no other feature passes once height is fixed)')
    elif g in ('extension', 'flexion'):
        mech.append(f'{g} needs the most friction: the sagittal moment pushes the cage along the anterior-posterior axis')
        red.append('raise the distraction height (strongest correlate of every slip read-out)')
    if post is not None and post >= 0.40:
        mech.append(f'extension pushes the cage posteriorly ({post:.2f} mm at the evaluation point; limit 0.55 mm): C3 rotates back and the posterior contact unloads')
        red.append('at the same distraction height: stiffer material near the contact faces, higher axial and bending stiffness, less height loss under 100 N (correlations -0.51, -0.45, -0.45, +0.45 with the extension posterior displacement)')
    if any('partial slip likely' in t for t in row.get('observation_tags', [])):
        mech.append('partial slip: the translation changes with the friction coefficient, so friction limits the motion')
        red.append('raise the effective friction of the faces (surface texture or teeth) - not modelled on this platform; needs a bench test of PLCL on bone')
    if c.get('changes_mm') and c.get('same_sign') and abs(c.get('total_change_mm') or 0) >= 0.1:
        mech.append(f"ratcheting: a small net slip in the same direction every cycle ({c['direction']})")
        red.append('remove the net slip per cycle: higher distraction or higher face friction; check with the 8-cycle run, not with a single motion')
    if c.get('changes_mm') and abs(c.get('largest_step_mm') or 0) >= 0.3:
        mech.append('sudden step in one cycle: stick-slip (the contact holds, then lets go at once)')
    return dict(mechanism=mech, redesign=red, basis='hypotheses from the row numbers and docs/DESIGN_PRINCIPLES.md (correlations at the same distraction height, not causes); no redesign was simulated')

def ramp_g_rows(folder, taken=()):
    """Ramp windows of the process-G pass-list study MURAMPG (results/method/fric/MURAMPG_CONCLUSION_AUDIT.md), in the form of the MURAMP rows:
    {design: {window: row}}. Read from the study file murampg.json and the per-window files that ops/murampg_read.py wrote (set pilot_murampGr).
    A design is taken only when the study file lists it with gate 2 passed (the new insertion reproduces the stored one) and it has no MURAMP
    row already (taken); a window that gate 4 excluded is not resolved; a window with no file is left out. No study file -> {}."""
    f = os.path.join(folder, 'murampg.json')
    if not os.path.exists(f): return {}
    out = {}
    for q, d in (json.load(open(f)).get('designs') or {}).items():
        if not (d.get('gate2') or {}).get('passed') or q in taken: continue
        for w in (d.get('windows') or {}):
            fw = os.path.join(folder, f'pilot_murampGr__{q}__{w}.json')
            if not os.path.exists(fw): continue
            x = {k: v for k, v in json.load(open(fw)).items() if k != 'curve'}; x['set'] = 'pilot_murampGr'
            if w in (d.get('excluded_gate4') or []): x['resolved'] = False
            out.setdefault(q, {})[w] = x
    return out


def build():
    R = {r['design']: r for r in csv.DictReader(open(os.path.join(E, 'results/method/mu_req_field.csv')))}
    V = {k: v for k, v in json.load(open(os.path.join(E, 'results/method/fric/verdicts.json'))).items() if not k.startswith('_')}
    C8 = json.load(open(os.path.join(E, 'results/method/e10/cyc8m03_summary.json')))['designs']
    fdt = os.path.join(E, 'results/method/e10/cyc8dt_summary.json'); CDT = json.load(open(fdt))['designs'] if os.path.exists(fdt) else {}
    CM = json.load(open(os.path.join(E, 'results/method/split/comp_by_design_merged.json')))   # QA D-20261217-20 (2026-12-21): the 8-cycle record that decided the class
    G8 = {}   # CYC8G / CYC8G2 run A records (process-G parent); used where collect_split.py wrote cycles_8_G
    for f8, tag in (('cyc8g.json', 'CYC8G'), ('cyc8g2.json', 'CYC8G2'), ('cyc8g3.json', 'CYC8G3')):
        f8 = os.path.join(E, 'results/method/e10', f8); d8 = json.load(open(f8)) if os.path.exists(f8) else {}
        for q, x in (d8.get('designs') or {}).items(): G8[q] = (tag, (x.get('runs') or {}).get('A') or {})
    fmr = os.path.join(E, 'results/method/muramp/summary.json'); MR = {}
    for r in (json.load(open(fmr))['rows'] if os.path.exists(fmr) else []):
        if r['set'] == 'pilot_murampr': MR.setdefault(r['design'], {})[r['window']] = r
    MR.update(ramp_g_rows(os.path.join(E, 'results/method/muramp'), set(MR)))
    ftc = os.path.join(E, 'results/method/slipout/tiedcov_summary.json'); TC = json.load(open(ftc))['designs'] if os.path.exists(ftc) else {}   # coverage run TIEDCOV (outside the verdict chain)
    ft2 = os.path.join(E, 'results/method/slipout/tiedcov2_summary.json'); TC2 = json.load(open(ft2))['designs'] if os.path.exists(ft2) else {}   # retarget round TIEDCOV2: both rounds merged per motion (its pre-registration, output list)
    fsv = os.path.join(E, 'results/method/fric/slipvec2.json'); SV = (json.load(open(fsv)).get('fill') or {}) if os.path.exists(fsv) else {}   # SLIPVEC2 (2026-12-14): contact utilisation at mu 0.3, NOT validated
    fkn = os.path.join(E, 'results/method/fric/muroot_kin.json'); KN = json.load(open(fkn))['windows'] if os.path.exists(fkn) else {}       # MUROOT: measured onset mode (6 designs)
    rows, ho = [], {}
    for p in sorted(R):
        r = R[p]; mu = {w: fnum(r.get('mu_req_' + w)) for w in WIN}
        scr = dict(available=bool(r['mu_req_max']), mu_req_per_motion=mu, mu_req_max=fnum(r['mu_req_max']), governing_motion=r['governing_window'] or None,
                   lower_bound=(r.get('lower_bound') in ('True', 'true', '1')), reason_none=r.get('no_mu_req_reason') or None, tied_class=r['verdict_class'])
        tc = TC.get(p)
        if tc and tc.get('n_windows'):                       # tied read-out of the coverage run: one amplitude pass, the design as built (its compression class is not changed)
            scr['coverage_run'] = dict(set='tied_cov_split', mu_req_per_motion=tc['mu_req'], reached=tc['reached'], mu_req_max=tc['mu_req_max'], governing_motion=tc['governing_motion'],
                                       six_windows=tc['six_windows'], lower_bound=tc['lower_bound'], sustained_compression=tc.get('sustained_compression'))
        t2 = TC2.get(p)   # QA D-20261217-12: a TIEDCOV2 value (six motions reached) replaces a screening lower bound in screening_rank (TIEDCOV2 pre-registration, output list)
        if t2 and scr.get('coverage_run'):                  # TIEDCOV2: a motion that reached the target in either round gives a value (round 2 first), else the larger lower bound
            scr['coverage_run'].update(set='tied_cov_split + tied_cov_split_b (TIEDCOV2 merge, two amplitude passes)', mu_req_per_motion={w: x['mu'] for w, x in t2['windows'].items()},
                                       reached={w: x['reached'] for w, x in t2['windows'].items()}, mu_req_max=t2['mu_req_max'], governing_motion=t2['governing_motion'],
                                       six_windows=t2['n_windows'] == 6, lower_bound=not t2['has_value'])
        fv = V.get(p); fr = dict(available=bool(fv), verdict=(fv or {}).get('verdict'), insertion_process=('process G' if 'G' in ((fv or {}).get('insertion_process') or '')[:12] else 'production') if fv else None, windows={})
        for w, x in ((fv or {}).get('windows') or {}).items():
            ev = x.get('eval_point'); post = x.get('post_at_rom') if ev == 'ROM' else x.get('post_at_1p5Nm'); m35 = (x.get('mu035') or {})
            same = m35.get('eval_point') == ev and m35.get('posterior_mm') is not None and post is not None and x.get('mu') == 0.3
            fr['windows'][w] = dict(usable=bool(x.get('usable')), eval_point=ev, posterior_mm=post, direction=(None if post is None else ('posterior' if post > 0 else 'anterior')),
                                    u_h_at_rom_mm=x.get('u_h_at_rom'), mu=x.get('mu'), change_vs_mu035_mm=(round(post - m35['posterior_mm'], 4) if same else None), fallback=x.get('fallback'))
        mr = MR.get(p, {}); res = {w: x for w, x in mr.items() if x.get('resolved')}
        direct = dict(available=bool(mr), source_set=(sorted({x.get('set') for x in mr.values() if x.get('set')}) or None), per_motion={w: dict(status=x['status'], mu_onset=x.get('mu_onset'), onset_axis=x.get('onset_axis'), mu_limit=x.get('mu_limit'), mu_end=x.get('mu_end')) for w, x in mr.items()})
        if mr and len(res) == len(WIN):
            on = {w: (x.get('mu_onset') or 0.0) for w, x in res.items()}; g = max(on, key=on.get); direct.update(mu_onset_max=on[g], governing_motion=g, all_six_resolved=True)
        elif mr:   # MURAMP audit 2026-12-14 (results/method/fric/MURAMP_CONCLUSION_AUDIT.md): fewer than six motions resolved -> only a lower bound, never the design value
            on = {w: x['mu_onset'] for w, x in res.items() if x.get('mu_onset') is not None}
            if on: g = max(on, key=on.get); direct.update(all_six_resolved=False, mu_onset_lower_bound=on[g], lower_bound_motion=g, motions_resolved=len(res),
                                                         note='at least this coefficient (largest onset of %d of 6 resolved motions); unresolved motions may need more' % len(res))
        hsrc, hc = (('CYC8DT (window step 0.005)', CDT[p]) if p in CDT and CDT[p].get('complete') else (('CYC8M03', C8[p]) if p in C8 else (None, None)))   # hold-out keeps its SLIPSHEET input set
        g8 = (CM.get(p) or {}).get('cycles_8_G'); fx = (CM.get(p) or {}).get('cycles_8_fix'); parent = 'one-step-release production parent'
        if g8 and g8.get('design') in G8:   # process-G 8-cycle record (CYC8G / CYC8G2 run A; an identical design shares its record)
            tg, a8 = G8[g8['design']]; src = f"{tg} {g8['design']} run A (window step 0.005)"; c = dict(peak_posterior_mm=a8.get('peak_posterior_mm'), complete=a8.get('complete'), state=a8.get('state'))
            parent = 'process-G parent (PI pending items 68 b and 69)'
        elif fx:   # NUMSTAB fix step CYC8P036 confirmed (window step 0.005)
            src, c = 'CYC8P036 (window step 0.005)', dict(peak_posterior_mm=fx.get('peak_posterior_mm'), complete=True, state=fx.get('state'))
        else:
            src, c = (('CYC8DT (window step 0.005)', CDT[p]) if p in CDT and CDT[p].get('complete') else (('CYC8M03', C8[p]) if p in C8 else (None, None)))
            if c and 'process G' in str(c.get('route') or ''): parent = 'process-G parent (the process-G insertion of this run itself; route in its record: %s)' % c['route']   # QA D-20261217-20 (2026-12-23): the parent comes from the record's own route, 11 rows said production before
        cyc = cycle_block(c.get('peak_posterior_mm') or [], c.get('complete'), c.get('state'), src) if c else dict(source=None, complete=False, reason='no repeated-motion run (only designs that passed the single motion were run)')
        if c: cyc['parent'] = parent + ('' if parent.startswith('process-G') else ' (PI pending item 68 b: designs still passing after the G56 switch-over are rerun from the process-G parent, CYC8G)')   # QA D-20261217-20: every report states the 8-cycle parent
        if g8 and g8.get('design') in G8: cyc.update(cycles_verdict=g8.get('verdict'), max_inplane_mm=(None if a8.get('max_inplane_mm') is None else round(a8['max_inplane_mm'], 4)))
        elif c and not fx:   # QA D-20261217-20 (2026-12-23): the any-direction numbers of the record that decided the class (collect_split.py stores them in cycles_8), e.g. p121 cycle 1 flexion 1.17 mm
            k8 = (CM.get(p) or {}).get('cycles_8') or {}; ov = k8.get('over_limit_peaks') or []
            if k8.get('max_inplane_mm') is not None: cyc['max_inplane_mm'] = round(k8['max_inplane_mm'], 4)
            if ov: cyc['over_limit_peaks'] = dict(n=len(ov), limit_mm=ANY_LIM, first=dict(cycle=ov[0].get('cycle'), window=ov[0].get('window'), inplane_mm=ov[0].get('inplane_mm'), source=ov[0].get('source')))
        if hc and hc.get('complete') and len(hc.get('peak_posterior_mm') or []) == 8: ho[p] = dict(source=hsrc, state=hc.get('state'), **holdout(hc['peak_posterior_mm']))
        rank = (None if direct.get('all_six_resolved')
                else (dict(value=scr['mu_req_max'], basis='screening (tied estimate' + (', lower bound' if scr['lower_bound'] else '') + ')', governing_motion=scr['governing_motion'],
                           direct_lower_bound=direct.get('mu_onset_lower_bound'), below_direct_lower_bound=(None if direct.get('mu_onset_lower_bound') is None else bool(scr['mu_req_max'] < direct['mu_onset_lower_bound']))) if scr['available'] and not (t2 and t2.get('has_value') and scr['lower_bound'] and scr.get('coverage_run'))
                      else (dict(value=scr['coverage_run']['mu_req_max'], basis='screening (coverage run, ' + ('two amplitude passes' if 'TIEDCOV2' in scr['coverage_run']['set'] else 'one amplitude pass') + (', lower bound' if scr['coverage_run']['lower_bound'] or not scr['coverage_run']['six_windows'] else '') + ('' if scr['coverage_run']['six_windows'] else ', from %d of 6 windows' % sum(v is not None for v in scr['coverage_run']['mu_req_per_motion'].values()))
                                 + ('; verdict class ' + str(scr['reason_none']) if scr['reason_none'] else '; replaces the screening lower bound ' + str(scr['mu_req_max'])) + ')', governing_motion=scr['coverage_run']['governing_motion']) if scr.get('coverage_run')
                            else dict(value=None, basis='none: ' + (scr['reason_none'] or 'no read-out'), governing_motion=None))))
        # pending item 64 甲' (2026-12-15, PI: the tied value only ranks; 「不再寫成最少需要的摩擦係數」): the minimum friction coefficient comes only from the
        # friction ramp test (six motions resolved); otherwise it is not measured (a lower bound when some motions resolved). The tied value moves to screening_rank.
        if rank is not None:
            rank['top_motion'] = rank.pop('governing_motion'); rank['status'] = "ranking only (tied estimate; not a minimum friction coefficient; pending item 64 甲')"
        best = (dict(value=direct['mu_onset_max'], basis='direct (friction ramp test, six motions resolved)', governing_motion=direct['governing_motion']) if direct.get('all_six_resolved')
                else dict(value=None, basis=('not measured: friction ramp test with %d of 6 motions resolved' % direct.get('motions_resolved', 0)) if direct.get('available') else 'not measured: no friction ramp test',
                          lower_bound=direct.get('mu_onset_lower_bound'), lower_bound_motion=direct.get('lower_bound_motion'), governing_motion=None))
        row = dict(design=p, family=r.get('family'), d_mm=fnum(r.get('d_mm')), E_soft=fnum(r.get('hp_E_soft')), E_hard=fnum(r.get('hp_E_hard')), theta=fnum(r.get('hp_theta')),
                   min_friction_coefficient=best, screening_rank=rank, screening=scr, friction_mu03=fr, direct_test=direct, repeated_motion=cyc,
                   computability=dict(screening=scr['available'], screening_coverage_run=bool(scr.get('coverage_run')), friction_single_motion=bool(fv and fv.get('verdict') != 'open'), direct_test=bool(direct.get('all_six_resolved')), repeated_motion=bool(cyc.get('complete'))))
        prof = {}   # slip profile (PI 2026-12-14: a vector of slip aspects; no single score, no probability wording)
        for w in ('flexion', 'extension'):
            s = SV.get(f'{p}/{w}') or {}
            prof[w] = dict(read_at=s.get('read_at'),
                           utilisation_top=dict(value=s.get('U_top'), mode='one-face slip at the C3 face', status='not validated (SLIPVEC2 rule 3 not passed)'),
                           utilisation_bottom=dict(value=s.get('U_bot'), mode='one-face slip at the C4 face', status='not validated (SLIPVEC2 rule 3 not passed)'),
                           utilisation_both=dict(value=s.get('U_both'), mode='both faces (expulsion)', status='not validated (SLIPVEC2 rule 2 not passed)'),
                           slipping_area_top=s.get('S_top'), slipping_area_bottom=s.get('S_bot'), contact_area_top=s.get('C_top'), contact_area_bottom=s.get('C_bot'),
                           onset_mode=dict(value=(KN.get(f'{p}/{w}') or {}).get('mode'), status='measured (friction ramp test)' if f'{p}/{w}' in KN else None))
        prof['expulsion_demand_tied'] = dict(value=scr['mu_req_max'], mode='both faces (expulsion)', status='ranking only (MURAMP 撤回; MUROOT: not the flexion/extension slip mode)')
        row['slip_profile'] = prof
        row['observation_tags'] = tags(row); row['hypotheses'] = hypotheses(row); rows.append(row)
    return rows, ho


def selftest():
    b = cycle_block([0.50, 0.52, 0.54, 0.56, 0.58, 0.60, 0.62, 0.64], True, 'steady', 'x'); f = b['forecast']
    ok = b['first_cycle_over_0p55'] == 4 and b['same_sign'] and abs(b['rate_last3_mm_per_cycle'] - 0.02) < 1e-9 and f['cycles_to_0p55'] == 0 and f['cycles_to_1p0'] == 18 and 'withheld' in cycle_block([0.5, 0.6, 0.9, 1.0, 1.1], True, None, 'x')['forecast']
    b2 = cycle_block([0.30, 0.28, 0.27, 0.26, 0.25, 0.24, 0.23, 0.22], True, 'steady', 'x'); ok &= b2['direction'] == 'anterior' and b2['forecast']['cycles_to_0p55'] is None
    h = holdout([0.5, 0.52, 0.54, 0.56, 0.58, 0.60, 0.62, 0.64]); ok &= abs(h['error_mm']) < 1e-9
    b3 = cycle_block([0.2, 0.2004, 0.2008, 0.2012, 0.2016], False, None, 'x'); ok &= b3['forecast']['resolvable'] is False and b3['forecast']['cycles_to_1p0'] is None
    print('slipout_sheet selftest', 'OK' if ok else 'FAIL'); return bool(ok)


if __name__ == '__main__':
    if '--test' in sys.argv: sys.exit(0 if selftest() else 1)
    os.makedirs(OUT, exist_ok=True); rows, ho = build()
    meta = dict(generated=time.strftime('%Y-%m-%d %H:%M'), n=len(rows), limits=dict(posterior_mm=POST_LIM, any_direction_mm=ANY_LIM, read_out_uncertainty_mm=U_READ),
                note='Compiled from existing read-outs; verdict files are not changed. mu 0.3 is the adopted coefficient (no bench value for PLCL on bone). observation_tags describe the numbers; they are not verified mechanisms. MURAMP (6 designs, audit results/method/fric/MURAMP_CONCLUSION_AUDIT.md): H1 撤回 - the tied required coefficient matched the measured onset coefficient in 3 of 20 resolved windows and was lower in the other 17, so a screening value is a ranking value, not the minimum friction. Pending item 64 甲′ (2026-12-15): min_friction_coefficient comes only from the friction ramp test; the tied value is in screening_rank (ranking only). MUROOT: flexion/extension onset is one-face slip (top face in flexion, bottom face in extension), lateral bending both faces; the tied value describes only the both-face (expulsion) mode. slip_profile: contact utilisation at mu 0.3 per face (1 = the face resultant at the friction limit); SLIPVEC2: no utilisation predicted the measured onset (rules 1-3 not passed), so these columns are descriptive and not validated.',
                counts=dict(screening=sum(r['computability']['screening'] for r in rows), screening_coverage_run=sum(r['computability']['screening_coverage_run'] for r in rows), friction_single_motion=sum(r['computability']['friction_single_motion'] for r in rows),
                            direct_test=sum(r['computability']['direct_test'] for r in rows), repeated_motion=sum(r['computability']['repeated_motion'] for r in rows)))
    json.dump(dict(_meta=meta, rows=rows), open(os.path.join(OUT, 'slipout_sheet.json'), 'w'), indent=1, ensure_ascii=False)
    err = [abs(x['error_mm']) for x in ho.values()]
    json.dump(dict(rule='rate = mean of the changes between cycles 2-5; predicted cycle 8 = cycle 5 + 3 x rate', designs=ho, n=len(ho), n_within_0p06=sum(e <= 0.06 for e in err),
                   max_abs_error_mm=max(err, default=None)), open(os.path.join(OUT, 'forecast_holdout.json'), 'w'), indent=1)
    with open(os.path.join(OUT, 'slipout_sheet.csv'), 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['design', 'family', 'd_mm', 'min_mu_direct', 'min_mu_basis', 'governing_motion_direct', 'screening_rank_value', 'screening_top_motion', 'fric03_verdict', 'ext_posterior_mm', 'flex_posterior_mm', 'ext_change_vs_035_mm',
                                       'cyc_source', 'cyc_complete', 'cyc_state', 'cyc1_mm', 'cyc_last_mm', 'cyc_rate_mm_per_cycle', 'cyc_direction', 'first_cycle_over_1mm', 'forecast_cycles_to_1mm', 'tags', 'mechanism_hypotheses', 'redesign_hypotheses', 'direct_lower_bound_mu', 'screening_below_direct_lower_bound', 'ext_U_top', 'ext_U_bot', 'ext_U_both', 'flex_U_top', 'flex_U_bot', 'flex_U_both', 'ext_onset_mode', 'flex_onset_mode'])
        for r in rows:
            fw = r['friction_mu03']['windows']; c = r['repeated_motion']; v = c.get('peak_posterior_mm') or []
            w.writerow([r['design'], r['family'], r['d_mm'], r['min_friction_coefficient']['value'], r['min_friction_coefficient']['basis'], r['min_friction_coefficient']['governing_motion'], (r['screening_rank'] or {}).get('value'), (r['screening_rank'] or {}).get('top_motion'), r['friction_mu03']['verdict'],
                        (fw.get('extension') or {}).get('posterior_mm'), (fw.get('flexion') or {}).get('posterior_mm'), (fw.get('extension') or {}).get('change_vs_mu035_mm'),
                        c.get('source'), c.get('complete'), c.get('state'), v[0] if v else None, v[-1] if v else None, c.get('rate_last3_mm_per_cycle'), c.get('direction'), c.get('first_cycle_over_1p0'),
                        (c.get('forecast') or {}).get('cycles_to_1p0'), ' | '.join(r['observation_tags']), ' | '.join(r['hypotheses']['mechanism']), ' | '.join(r['hypotheses']['redesign']), (r['direct_test'] or {}).get('mu_onset_lower_bound'), (r['screening_rank'] or {}).get('below_direct_lower_bound')]
                       + [r['slip_profile'][w][q]['value'] for w in ('extension', 'flexion') for q in ('utilisation_top', 'utilisation_bottom', 'utilisation_both')] + [r['slip_profile'][w]['onset_mode']['value'] for w in ('extension', 'flexion')])
    print(json.dumps(meta['counts']), 'hold-out n', len(ho))
