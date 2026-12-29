"""Program judge of the round-2 comparison (docs/ROUND2_ARCHITECTURE.md sections B' and E; results/round2/prereg.json and its amendments).

No language model scores anything in round 2. This program computes, from files only:
  novelty   distance of a compiled design to the frozen baseline archive and to the earlier designs of its round, in the descriptor space
            of the pre-registration (12 descriptors of ops/descriptors.py, each divided by its standard deviation over the baseline
            meshes; scale and floor are the FROZEN numbers of prereg.json, not recomputed). Order inside a round: R-.., then B-.., then
            the audit-lane design (amendment a). The mesh of the REFERENCE height (0.8 mm) is used: the pre-registration does not say
            which of the two meshes of a design is compared, so this is an implementer's choice (recorded in every output).
  cards     outcome of every experiment card: mu_req of the design against mu_req of its ablation twin, both from the tied screening at
            the loosened height (results/method/mu_req_field.csv), floor and words from prereg.json: confirmed / refuted / inconclusive.
            The card must be older than the first start of the two runs it judges (hash file time against started_at).
  arms      the table of the pre-registered metrics per arm and the one-sided Fisher test B against R. Classes come from
            results/method/mu_req_field.csv (verdict_class) and windows from results/method/fric/verdicts.json, so a design counts only
            after the verdict chain has read its sets. Nothing is claimed here: the claim rule (14 designs per arm) is printed with the table.
  selftest  the descriptor scale and the novelty floor recomputed from today's archive tables against the frozen numbers, the card rule
            and the Fisher numbers of amendment c on made-up inputs. Writes results/round2/score_selftest.json.

usage: python ops/r2_score.py selftest
       python ops/r2_score.py novelty <batch>          reads work/round2/<batch>/designs.json, writes work/round2/<batch>/novelty.json
       python ops/r2_score.py cards <batch>            reads work/round2/<batch>/B/lot.json + B/cards/<idea>.json, writes work/round2/<batch>/cards_scored.json
       python ops/r2_score.py arms <batch> [...]       several batches = several rounds pooled; writes work/round2/<first batch>/arms.json
"""
import os, sys, json, glob, time
import numpy as np

EVO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(EVO, 'ops'))
PLAT = os.path.join(os.path.dirname(EVO), 'biocage_simulation_test_oct2026')
PREREG = os.path.join(EVO, 'results/round2/prereg.json')
H_REF, H_LOOSE = 0.8, 0.5                         # amendment b (PI 2026-11-18, delegated)
ARM_ORDER = ('R', 'B', 'audit')                   # amendment a: novelty order inside a round


def prereg(): return json.load(open(PREREG))


def scale(P=None):
    import descriptors as D
    P = P or prereg(); sd = np.array([P['distance']['descriptor_sd'][k] for k in D.NAMES], float)
    return np.where(sd > 0, sd, 1.0)                # 'constant ones left unscaled'


def vec(npz):
    import descriptors as D
    d = D.descriptors(npz); return np.array([d[k] for k in D.NAMES], float)


def archive_vectors():
    """descriptor vectors of the baseline meshes: every mesh that a design of the archive table uses (ops/surrogate_fit.load)"""
    import surrogate_fit as S, descriptors as D
    rows, _, _ = S.load()
    r2 = {r['id'] for r in json.load(open(os.path.join(EVO, 'results/round2/case_ids.json'))).get('rows', [])}      # amendment 2026-12-28c: the baseline archive is the frozen one; the cases of round 2 entered the official table
    rows = [r for r in rows if r['design'] not in r2]; meshes = sorted({r['mesh'] for r in rows})                    # on 2026-12-26 and are not part of it
    return meshes, np.array([[r['_desc'][k] for k in D.NAMES] for m in meshes for r in [next(q for q in rows if q['mesh'] == m)]], float), len(rows)


def nearest(x, Y, sd):
    if not len(Y): return float('inf'), None
    d = np.sqrt((((Y - x) / sd) ** 2).sum(1)); k = int(np.argmin(d)); return float(d[k]), k


def earlier_rounds(batch):
    """compiled designs of the real batches of EARLIER rounds (arms R, B, audit lane; mesh at the reference height) -> [(batch:design, vector)].
    Amendment 2026-12-28c: from the batch after r1 a design near a design of an earlier round is not new."""
    me = json.load(open(os.path.join(EVO, 'work/round2', batch, 'config.json'))); out = []
    for f in sorted(glob.glob(os.path.join(EVO, 'work/round2/*/config.json'))):
        C = json.load(open(f)); bd = os.path.dirname(f)
        if C.get('test') or C.get('batch') == batch or int(C.get('round') or 0) >= int(me.get('round') or 0) or not os.path.exists(os.path.join(bd, 'designs.json')): continue
        for d in json.load(open(os.path.join(bd, 'designs.json')))['designs']:
            npz = d.get('mesh', {}).get(f'{H_REF:g}')
            if d.get('kind', 'design') == 'design' and d['arm'] in ARM_ORDER and npz and os.path.exists(npz): out.append((f"{C['batch']}:{d['design']}", vec(npz)))
    return out


def refuse_if_scored(batch):
    """amendments 2026-12-28c, f and g: a batch with its final score marker keeps its score files; cards, novelty and the arm table are not computed again
    (each of the three writes a file of the batch; the arm table of several batches is written in the folder of the first one named)."""
    if os.path.exists(os.path.join(EVO, 'work/round2', batch, 'markers/score.done')):
        raise SystemExit(f'refused: batch {batch} has its final score (markers/score.done); a stored score file is never computed again (amendments 2026-12-28c, 2026-12-28f and 2026-12-28g)')


def novelty(batch):
    refuse_if_scored(batch)
    P = prereg(); sd = scale(P); floor = P['distance']['novelty_floor']; meshes, A, _ = archive_vectors(); E = earlier_rounds(batch); EA = np.array([v for _, v in E]) if E else np.zeros((0, len(sd)))
    bd = os.path.join(EVO, 'work/round2', batch); designs = json.load(open(os.path.join(bd, 'designs.json')))['designs']
    order = [d for arm in ARM_ORDER for d in sorted((x for x in designs if x['arm'] == arm and x.get('kind', 'design') == 'design'), key=lambda x: x['design'])]      # twins and replicates are not part of the order
    seen = []; names = []; out = []
    for d in order:
        npz = d.get('mesh', {}).get(f'{H_REF:g}')
        if not npz or not os.path.exists(npz): out.append(dict(design=d['design'], arm=d['arm'], new=None, why='no compiled mesh at the reference height')); continue
        x = vec(npz); da, ka = nearest(x, A, sd); dr, kr = nearest(x, np.array(seen), sd) if seen else (float('inf'), None); de, ke = nearest(x, EA, sd)
        out.append(dict(design=d['design'], arm=d['arm'], distance_to_archive=round(da, 4), nearest_archive_mesh=meshes[ka], distance_to_earlier_design=None if kr is None else round(dr, 4),
                        nearest_earlier_design=None if kr is None else names[kr], distance_to_earlier_round=None if ke is None else round(de, 4), nearest_design_of_an_earlier_round=None if ke is None else E[ke][0],
                        new=bool(min(da, dr, de) > floor)))
        seen.append(x); names.append(d['design'])
    res = dict(written=time.strftime('%Y-%m-%d %H:%M'), batch=batch, novelty_floor=floor, order='R, then B, then audit (amendment a)', mesh_used=f'reference height {H_REF} mm (implementer choice: not fixed by the pre-registration)',
               not_in_order='arm A designs, twins, replicates', designs_of_earlier_rounds_compared=len(E), designs=out)
    json.dump(res, open(os.path.join(bd, 'novelty.json'), 'w'), indent=1); return res


def card_outcome(direction, mu_design, mu_twin, floor):
    """prereg.json experiment_cards.outcomes: confirmed = difference in the predicted direction beyond the floor; refuted = beyond the floor in
    the other direction; inconclusive = inside the floor or a run not computable"""
    if mu_design is None or mu_twin is None: return 'inconclusive', None
    diff = mu_design - mu_twin; want = -1 if direction == 'lower' else 1
    if abs(diff) <= floor + 1e-12: return 'inconclusive', diff          # a difference equal to the floor is not beyond it (binary rounding of the csv numbers)
    return ('confirmed' if diff * want > 0 else 'refuted'), diff


def card_decided(diff, lb_design, lb_twin):
    """amendment 2026-12-28c (in force from the batch after r1): the table marks a case as a LOWER BOUND when one of its six windows did not reach its
    evaluation moment; its true value is that number or more. "The design needs more than the twin" is decided only when the twin's value is exact,
    "the design needs less" only when the design's value is exact. A card that is not decided is inconclusive."""
    return None if diff is None else bool(not lb_twin if diff > 0 else not lb_design)


def card_marked(*cells):
    """amendment 2026-12-28f: is there a lower-bound mark to read for every case of a card? A table without the lower_bound column, or an empty cell, gives none:
    the card is then not decided (an absent mark is not "an exact value")."""
    return bool(cells) and all(str(x if x is not None else '').strip().lower() in ('true', '1', 'false', '0') for x in cells)


def mu_req_table():
    import csv
    f = os.path.join(EVO, 'results/method/mu_req_field.csv')
    return {r['design']: r for r in csv.DictReader(open(f))}


def first_start(pid):
    ts = [os.path.getmtime(f) for f in glob.glob(os.path.join(PLAT, 'human_study/al_v2/r2_tied_*', pid + '_gpu*', 'started_at*'))]
    return min(ts) if ts else None


def cards(batch):
    refuse_if_scored(batch); refuse_on_gaps([batch])
    P = prereg(); floor = P['experiment_cards']['noise_floor_mu_req']; bd = os.path.join(EVO, 'work/round2', batch); T = mu_req_table()
    designs = {d['design']: d for d in json.load(open(os.path.join(bd, 'designs.json')))['designs']}; out = []
    lot = json.load(open(os.path.join(bd, 'B/lot.json')))['kept']          # cards are files per IDEA, stamped before the draw; the draw names the designs
    for k in lot:
        f = os.path.join(bd, 'B/cards', k['idea_id'] + '.json')
        if not os.path.exists(f): out.append(dict(design=k['design'], idea_id=k['idea_id'], outcome='inconclusive', why='no card')); continue
        c = dict(json.load(open(f)), design=k['design']); d = designs.get(c['design']); tw = designs.get(c['design'] + 't')
        pid = (d or {}).get('case_ids', {}).get(f'{H_LOOSE:g}'); tid = (tw or {}).get('case_ids', {}).get(f'{H_LOOSE:g}')
        mu = lambda p: float(T[p]['mu_req_max']) if p in T and T[p].get('mu_req_max') not in (None, '') else None
        oc0, diff = card_outcome(c['predicted_direction'], mu(pid) if pid else None, mu(tid) if tid else None, floor); cell = lambda p: str((T.get(p) or {}).get('lower_bound', '')).strip().lower(); lb = lambda p: bool(p) and cell(p) in ('true', '1')
        marked = bool(pid and tid) and card_marked(cell(pid), cell(tid))
        oc, why = ((oc0, None) if (oc0 == 'inconclusive' or (marked and card_decided(diff, lb(pid), lb(tid)))) else
                   ('inconclusive', 'a lower bound leaves the sign of the difference open (amendment 2026-12-28c)' if marked else 'no lower-bound mark to read for the design or the twin (amendment 2026-12-28f)'))
        hf = f[:-5] + '.sha256'; t_card = os.path.getmtime(hf) if os.path.exists(hf) else None; starts = [t for t in (first_start(pid) if pid else None, first_start(tid) if tid else None) if t]
        out.append(dict(design=c['design'], idea_id=c.get('idea_id'), predicted_direction=c['predicted_direction'], case=pid, twin_case=tid, mu_req=mu(pid) if pid else None, mu_req_twin=mu(tid) if tid else None,
                        difference=diff, floor=floor, outcome=oc, outcome_by_the_numbers=oc0, lower_bound=lb(pid), lower_bound_twin=lb(tid), why=why, card_sha256_file=os.path.exists(hf), card_before_first_start=(None if not starts or t_card is None else bool(t_card < min(starts)))))
    res = dict(written=time.strftime('%Y-%m-%d %H:%M'), batch=batch, readout='mu_req from tied screening at the loosened height, design against twin (amendment a)', cards=out,
               counts={k: sum(1 for c in out if c['outcome'] == k) for k in ('confirmed', 'refuted', 'inconclusive')})
    json.dump(res, open(os.path.join(bd, 'cards_scored.json'), 'w'), indent=1); return res


def fisher_one_sided(a, n1, b, n2):
    """P(first arm has >= a successes) under no difference; one-sided Fisher exact test (prereg.json comparisons.test)"""
    from scipy.stats import fisher_exact
    return float(fisher_exact([[a, n1 - a], [b, n2 - b]], alternative='greater')[1])


def refuse_on_gaps(batches):
    """No card outcome and no arm table while a case of the batch has a deck and no run to an end (ops/r2_round.py run_gaps; round-2 amendments 2026-12-23c and 23e):
    such a case is not an outcome of its design. A test batch has no deck and is not checked (the build step refuses a test batch). A batch that is not a test
    batch and has no designs.json is refused, not skipped (audit finding D-20261223-88)."""
    import r2_round as RR
    for b in batches:
        C = RR.cfg(b); f = os.path.join(EVO, 'work/round2', b, 'designs.json')
        if C.get('test'): continue
        if not os.path.exists(f): sys.exit(f'refused: batch {b} has no designs.json (steps merge, ids, designs of ops/r2_round.py first)')
        g = RR.run_gaps(C, json.load(open(f)))
        if g: sys.exit(f"refused: {len(g)} case(s) of batch {b} have a deck and no run to an end ({', '.join(sorted({x['state'] for x in g}))}); see `python ops/r2_round.py status {b}`")


def arms(batches):
    refuse_if_scored(batches[0]); refuse_on_gaps(batches)
    T = mu_req_table(); vf = os.path.join(EVO, 'results/method/fric/verdicts.json'); V = json.load(open(vf)) if os.path.exists(vf) else {}
    rows = []
    for b in batches:
        bd = os.path.join(EVO, 'work/round2', b); nov = {d['design']: d for d in json.load(open(os.path.join(bd, 'novelty.json')))['designs']} if os.path.exists(os.path.join(bd, 'novelty.json')) else {}
        for d in json.load(open(os.path.join(bd, 'designs.json')))['designs']:
            if d['arm'] not in ('A', 'B', 'R') or d.get('kind') in ('twin', 'replicate'): continue      # excluded_from_comparison of prereg.json
            ref = d['case_ids'].get(f'{H_REF:g}'); loo = d['case_ids'].get(f'{H_LOOSE:g}'); w = lambda p: (V.get(p) or {}).get('windows') or {}
            usable = lambda p: all((w(p).get(k) or {}).get('usable') for k in ('flexion', 'extension'))
            ext = (w(loo).get('extension') or {}) if loo else {}; post = ext.get('post_at_1p5Nm') if ext.get('eval_point') == '1.5Nm' else ext.get('post_at_rom')
            cls = (T.get(ref) or {}).get('verdict_class')
            rows.append(dict(batch=b, arm=d['arm'], design=d['design'], built=bool(d.get('built')), valid=bool(d.get('built') and ref and loo and usable(ref) and usable(loo)),
                             new=(nov.get(d['design']) or {}).get('new'), final_class=cls, passing=cls == 'PASS', holds_when_loosened=bool(loo and usable(loo) and post is not None and post < 0.45)))
    tab = {}
    for arm in ('A', 'B', 'R'):
        r = [x for x in rows if x['arm'] == arm]; n = len(r)
        tab[arm] = dict(proposed=n, built=sum(x['built'] for x in r), valid=sum(x['valid'] for x in r), valid_novel=sum(bool(x['valid'] and x['new']) for x in r), passing=sum(x['passing'] for x in r),
                        passing_novel=sum(bool(x['passing'] and x['new']) for x in r), holds_when_loosened=sum(x['holds_when_loosened'] for x in r), pass_and_holds=sum(bool(x['passing'] and x['holds_when_loosened']) for x in r))
    nb, nr = tab['B']['proposed'], tab['R']['proposed']
    res = dict(written=time.strftime('%Y-%m-%d %H:%M'), batches=list(batches), per_arm=tab, designs=rows,
               primary=dict(metric='passing-novel designs per design proposed, B against R', B=f"{tab['B']['passing_novel']} of {nb}", R=f"{tab['R']['passing_novel']} of {nr}",
                            p_one_sided_fisher=fisher_one_sided(tab['B']['passing_novel'], nb, tab['R']['passing_novel'], nr) if nb and nr else None),
               claim_rule='no claim of an advantage before 14 designs per arm (2 rounds); round 1 is reported descriptively (amendment c)',
               claim_allowed=bool(min(nb, nr) >= 14), not_computed_here=['per GPU-hour values (need the resource files of the runs)', 'archive cells', 'hypervolume gain', 'mechanism tags with a passing design (work/round2/<batch>/B/tags.json x passing)'])
    json.dump(res, open(os.path.join(EVO, 'work/round2', batches[0], 'arms.json'), 'w'), indent=1); return res


def selftest():
    import descriptors as D, tempfile
    global EVO
    P = prereg(); out = dict(written=time.strftime('%Y-%m-%d %H:%M'), checks={})
    meshes, A, n_designs = archive_vectors(); sd_frozen = np.array([P['distance']['descriptor_sd'][k] for k in D.NAMES]); mean_frozen = np.array([P['distance']['descriptor_mean'][k] for k in D.NAMES])
    sd = scale(P); nn = [nearest(A[i], np.delete(A, i, 0), sd)[0] for i in range(len(A))]
    out['archive'] = dict(designs=n_designs, meshes=len(meshes), frozen_designs=P['baseline_archive']['designs'], frozen_meshes=P['baseline_archive']['meshes'],
                          mean_max_abs_diff=float(np.abs(A.mean(0) - mean_frozen).max()), sd_max_abs_diff=float(np.abs(A.std(0) - sd_frozen).max()),
                          floor_recomputed=round(float(max(nn)), 4), floor_frozen=P['distance']['novelty_floor'])
    c = out['checks']
    c['archive_counts_match_the_frozen_baseline'] = out['archive']['designs'] == out['archive']['frozen_designs'] and out['archive']['meshes'] == out['archive']['frozen_meshes']
    c['descriptor_scale_reproduced'] = out['archive']['mean_max_abs_diff'] < 5e-5 and out['archive']['sd_max_abs_diff'] < 5e-5
    c['novelty_floor_reproduced'] = abs(out['archive']['floor_recomputed'] - out['archive']['floor_frozen']) < 5e-4
    c['an_archive_mesh_is_never_new'] = all(nearest(a, A, sd)[0] == 0.0 for a in A[:5])
    f = P['experiment_cards']['noise_floor_mu_req']
    cases = [(('lower', 0.10, 0.12, f), 'confirmed'), (('lower', 0.12, 0.10, f), 'refuted'), (('lower', 0.100, 0.104, f), 'inconclusive'), (('higher', 0.12, 0.10, f), 'confirmed'),
             (('lower', None, 0.10, f), 'inconclusive'), (('lower', 0.10, 0.10 + f, f), 'inconclusive')]
    c['card_rule'] = all(card_outcome(*a)[0] == w for a, w in cases)
    import shutil; tb = os.path.join(EVO, 'work/round2/_selftest_later_round')
    try:
        os.makedirs(tb, exist_ok=True); json.dump(dict(batch='_selftest_later_round', round=99, test=True), open(os.path.join(tb, 'config.json'), 'w')); er = earlier_rounds('_selftest_later_round')
        real = [os.path.dirname(f) for f in glob.glob(os.path.join(EVO, 'work/round2/*/config.json')) if not json.load(open(f)).get('test') and os.path.exists(os.path.join(os.path.dirname(f), 'designs.json'))]
        c['designs_of_earlier_rounds_are_seen_and_a_test_batch_is_not'] = (not real and not er) or (bool(er) and all(n.split(':')[0] in [os.path.basename(r) for r in real] for n, _ in er) and not any(n.startswith('_selftest') for n, _ in er)
                                                                                                  and all(not earlier_rounds(os.path.basename(r)) for r in real if json.load(open(os.path.join(r, 'config.json'))).get('round') == 1))
    finally: shutil.rmtree(tb, ignore_errors=True)
    keep = EVO; tmp = tempfile.mkdtemp(prefix='r2_score_')      # amendment 2026-12-28g: none of the three score functions runs for a batch with its final score marker
    try:
        EVO = tmp; os.makedirs(os.path.join(tmp, 'work/round2/zz/markers'))
        def refuses(f, *a):
            try: f(*a); return False
            except SystemExit as e: return 'has its final score' in str(e)
        free = not refuses(refuse_if_scored, 'zz'); open(os.path.join(tmp, 'work/round2/zz/markers/score.done'), 'w').write('{}')
        c['a_batch_with_its_final_score_is_not_scored_again'] = free and refuses(cards, 'zz') and refuses(novelty, 'zz') and refuses(arms, ['zz']) and os.listdir(os.path.join(tmp, 'work/round2/zz')) == ['markers']
    finally: EVO = keep
    c['card_lower_bound_rule'] = (card_decided(0.03, True, False) is True and card_decided(0.03, False, True) is False and card_decided(0.03, True, True) is False and card_decided(-0.03, True, False) is False
                                  and card_decided(-0.03, False, True) is True and card_decided(-0.03, False, False) is True and card_decided(None, False, False) is None
                                  and card_marked('True', 'False') and card_marked('false', '1') and not card_marked('', 'False') and not card_marked('True', None) and not card_marked('True', 'yes'))
    gaps = {7: [(4, 0), (6, 1), (7, 2)], 14: [(4, 0), (6, 1), (8, 2)], 21: [(5, 0), (6, 1), (8, 2)]}          # amendment c, detectable gaps at 5 %
    out['fisher'] = {str(n): [dict(b=a, r=b, p=round(fisher_one_sided(a, n, b, n), 4), p_one_less=round(fisher_one_sided(a - 1, n, b, n), 4)) for a, b in g] for n, g in gaps.items()}
    c['fisher_reproduces_the_detectable_gaps'] = all(x['p'] <= 0.05 < x['p_one_less'] for g in out['fisher'].values() for x in g)
    out['pass'] = all(c.values()); json.dump(out, open(os.path.join(EVO, 'results/round2/score_selftest.json'), 'w'), indent=1); return out


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'selftest': r = selftest(); print(json.dumps(r, indent=1)); sys.exit(0 if r['pass'] else 1)
    elif cmd == 'novelty': r = novelty(sys.argv[2]); print(json.dumps(r['designs'], indent=1))
    elif cmd == 'cards': r = cards(sys.argv[2]); print(json.dumps(r['counts']))
    elif cmd == 'arms': r = arms(sys.argv[2:]); print(json.dumps({k: r[k] for k in ('per_arm', 'primary', 'claim_rule', 'claim_allowed')}, indent=1))
    else: print(__doc__); sys.exit(2)
