"""Post-process split physio_rot runs (al_v2/physio_rot_split2; physio_rot_split is invalid: rotation not applied) (h30/h31: one insertion, six independent window restarts) and merge them into the
per-design slip (e04) and compression (e05) verdicts.

Each ended window dir w_<name> is a self-contained case (single-window physio_schedule.json), so e04 / e05 run on it as is.
Per design and window the split result replaces the earlier one when it reached the target moment (or when there was none).
Compression rule (user, 2026-10-31): sustained after insertion <= 15 %, peak during each motion <= 25 %, 99th percentile.
2026-11-02: every design gets 'class' / 'reason' (PASS, DESIGN/compression-*, [觀測]/amplitude, [觀測]/integrity,
[多元]/computability, DESIGN/compression-sustained-lowerbound; 2026-11-04 after the tied screening: DESIGN/dislocation-friction,
DESIGN/interface-shear-provisional, DESIGN/radial-mix-excluded, [多元]/friction-computability, [觀測]/friction-window, [觀測]/friction-not-run) -> verdict_classes_merged.json; windows without a valid logged state are
rejected (window_check from e04); old folder names in result files are normalised.
usage: python ops/collect_split.py [workers]   (incremental: windows already processed are skipped)
"""
import os, sys, glob, json, subprocess
from concurrent.futures import ThreadPoolExecutor

E = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = '/raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026/human_study/al_v2/'
OLD_R = ('/raid/jupyter-alz.ee09/projects/claude-work/biocage stimulation test 1/human_study/al_v2/',       # folder renamed 2026-11-01 / 11-02
         '/raid/jupyter-alz.ee09/projects/claude-work/biocage_stimulation_test_oct2026/human_study/al_v2/')
def norm_case(case):
    for o in OLD_R: case = case.replace(o, R)
    return case
OUT = os.path.join(E, 'results/method/split'); os.makedirs(OUT, exist_ok=True)
WIN = ('flexion', 'extension', 'LB_right', 'LB_left', 'AR_left', 'AR_right')
SUS, PEAK = 0.15, 0.25
ended = lambda log: os.path.exists(log) and any(k in open(log, errors='ignore').read()[-4000:] for k in ('N O R M A L', 'E R R O R'))

SETS = ('physio_rot_split2', 'physio_rot_split3', 'physio_rot_split4', 'r2_tied_split', 'r2_tied_split_b', 'r2_tied_split_c')   # split3 / split4 = second / third pass with retargeted amplitudes (2026-10-31)
wds = [w for s in SETS for w in sorted(glob.glob(R + s + '/p*/w_*')) if ended(w + '/case.log') and os.path.exists(w + '/case.xplt')]
set_of = lambda w: w.split('/al_v2/')[1].split('/')[0]

# PI pending item 34 (c), applied 2026-12-13 under the standing authorisation (revocable): a stored read-out is read again when its read program is newer.
# Split-window read-outs are read again here; a stale whole-run read-out (results/method/e04_rot, e05) stops the chain (ops/reread_tied_cache.py stage + install).
# 2026-12-13 08:0x (audit D-20261213-19): the read programs of a read-out are its own program AND what it imports for the rule (e03: state filter and
# interpolation; common/xplt.py: the result-file reader), the same list as ops/fric_compression.py READ_PROGRAMS.
PROG = {'e04': ('methods/e04_dislocation.py', 'methods/e03_mu_req.py', 'common/xplt.py'), 'e05': ('methods/e05_compression.py', 'methods/e03_mu_req.py', 'common/xplt.py')}
def fresh(o, m): return os.path.exists(o) and os.path.getmtime(o) >= max(os.path.getmtime(os.path.join(E, q)) for q in PROG[m])   # a missing read program is an error, not "fresh"

def one(w):
    # file tag: <design dir>__<window> for the original split2 set, <set>__<design dir>__<window> for later sets
    tag = (('' if set_of(w) == 'physio_rot_split2' else set_of(w) + '__') + os.path.basename(os.path.dirname(w)) + '__' + os.path.basename(w)[2:])
    rc = 0
    for m, s, to in (('e04', 'methods/e04_dislocation.py', 1500), ('e05', 'methods/e05_compression.py', 2400)):
        o = os.path.join(OUT, f'{tag}.{m}.json')
        if fresh(o, m): continue
        r = subprocess.run(['timeout', str(to), sys.executable, os.path.join(E, s), w, o + '.tmp'], capture_output=True, text=True)
        if r.returncode or not os.path.exists(o + '.tmp'): open(os.path.join(OUT, f'{tag}.{m}.err'), 'w').write(r.stderr[-3000:]); rc = 1
        else: os.replace(o + '.tmp', o)
    return rc

with ThreadPoolExecutor(int(sys.argv[1]) if len(sys.argv) > 1 else 3) as ex: rc = list(ex.map(one, wds))

# ---- aggregate from EVERY per-run result file (reproducible; no hand-merged intermediates, 2026-10-31) ----
# A per-run file is keyed by its case directory. Runs in invalid sets are excluded explicitly. Among valid results of one
# design and window: a window that reached 1.5 N m beats one that did not; then the preferred run set (independent dynamic
# windows first); then the larger |M| (closer to / further past the target). The insertion state (sustained compression)
# takes the preferred set that has it. Sources are recorded per value.
import re
INVALID = ('invalid', 'physio_rot_split/', 'physio_rot_split_test', 'cases_invalid', 'physio_test', 'facet_test', 'lb_test', 'physio_rot_facet')
ORDER = ('r2_tied_split_c', 'r2_tied_split_b', 'r2_tied_split', 'physio_rot_split4', 'physio_rot_split3', 'physio_rot_split2', 'physio_rot_dyn2', 'physio_rot_dyn', 'physio_rot_r2', 'physio_rot')
rank = lambda case: next((i for i, s in enumerate(ORDER) if f'/{s}/' in case + '/'), len(ORDER))
pid = lambda case: (re.search(r'/(p\d{3})', case) or [None, None])[1]
valid = lambda case: not any(k in case for k in INVALID)
e04c, e05c, rejected = {}, {}, {}                              # design -> window -> [candidates]; rejected windows (integrity)
stale = []                                                  # stored read-outs the merge would take that are older than their read program (item 34 (c))
for f in sorted(glob.glob(os.path.join(E, 'results/method/e04_rot/*.json'))) + sorted(glob.glob(os.path.join(OUT, '*.e04.json'))):   # sorted (2026-12-07): the 'source' label of a pooled value must not depend on the directory listing order
    if os.path.basename(f) in ('best_by_design.json', 'failed_runs_lastJ.json'): continue
    j = json.load(open(f)); case = norm_case(j.get('case', ''))
    if not case or not valid(case) or not pid(case): continue
    if not fresh(f, 'e04'): stale.append(f); continue
    for wn, r in j['windows'].items():                      # a window can be the string 'missing' (no state near the target)
        if wn not in WIN or not isinstance(r, dict): continue
        chk = r.get('window_check')                          # 2026-11-02: a window without a single valid logged state is not a result
        if chk is not None and chk.get('n_rows', 1) - chk.get('n_invalid', 0) <= 0:
            rejected.setdefault(pid(case), []).append(f'{wn}: no valid drive state ({os.path.relpath(case, R)})'); continue
        e04c.setdefault(pid(case), {}).setdefault(wn, []).append((r, case, rank(case)))
for f in sorted(glob.glob(os.path.join(E, 'results/method/e05/*.json'))) + sorted(glob.glob(os.path.join(OUT, '*.e05.json'))):
    b = os.path.basename(f)
    if b in ('by_design.json', 'verdict_lists.json') or '__' not in b: continue
    parts = b.split('__')
    if f.startswith(OUT):                                   # split window result: [<set>__]<design dir>__<window>.e05.json
        st, dd, wn_ = (parts if len(parts) == 3 else ['physio_rot_split2'] + parts)
        case = R + f'{st}/{dd}/w_{wn_[:-9]}'
    else:                                                   # sequential run result: <set>__<design dir>.json
        s, d = parts[0], '__'.join(parts[1:]); case = R + f'{s}/{d[:-5]}'
    if not valid(case) or not pid(case): continue
    if not fresh(f, 'e05'): stale.append(f); continue
    j = json.load(open(f)); e05c.setdefault(pid(case), {'sus': [], 'win': {}})
    if j.get('sustained') is not None: e05c[pid(case)]['sus'].append((j['sustained'], case, rank(case)))
    for wn, cw in j['windows'].items():
        if wn in WIN and cw and cw.get('peak') is not None: e05c[pid(case)]['win'].setdefault(wn, []).append((cw, case, rank(case)))
if stale: sys.exit(f'STALE READ-OUT CACHE: {len(stale)} stored read-outs are older than their read program (first: {os.path.relpath(stale[0], E)}). '
                   'Nothing was written. Read them again (python ops/reread_tied_cache.py stage, then install <backup dir>) and rerun.')
# ---- duplicate designs (PI 2026-11-03, T26): the AL sampled identical cage parameters under different ids (p082=p088,
# p092=p117, p093=p145, p100=p142; only the h28 amplitudes differ). Their window and insertion evidence is pooled, so every
# id of a group is judged on the union; the record says which ids it shares evidence with.
def signature(case_json):
    # 2026-11-04: only the parameters that define the design, so identical designs are found across sets (the full parameter
    # dict differs between solver classes, and designs without a split run were never compared: p077 = p139, p143 = p092 = p117,
    # p086 = p100 = p142, p051 = p075, p095 = p128 were missed)
    p = json.load(open(case_json)).get('params', {})
    return json.dumps([os.path.basename(p.get('cage_npz', '')), *(p.get(k) for k in ('E_hard', 'E_soft', 'theta', 'sig_hard', 'sig_soft', 'nu_soft', 'cage_mat'))], sort_keys=True)
# Run sets held out of the record (2026-12-26): the folders of round 2 of the design evolution. Whether their designs enter this record is PI pending
# item 98 (not decided). Without this line a round-2 replicate of an archive design entered on the archive design's evidence (p158 = p122,
# p159 = p086 = p100 = p142: two new rows and four changed 'duplicates' fields in a chain run of 2026-12-26 in a copied tree).
# The hold is in force only while no round-2 set is among SETS. A chain that is told to read round-2 sets (the round-2 mirror adds them to SETS;
# a decision of item 98 would do the same here) scans their folders as every other set, with no further line to change. The first form
# (2026-12-26 03:37, a fixed hold) would have left such a chain with rows of round-2 designs that are not pooled with their archive twins and
# have no design features, without any error (layer-B audit D-20261226-27). The mirror built 2026-12-25 holds the program as it was.
# By the first part of the set name (not by 'r2' anywhere in it: physio_rot_r2 is an archive set).
R2_PREFIX = ('r2_', 'pilot_mu03_r2')
HELD_PREFIX = () if any(s.startswith(R2_PREFIX) for s in SETS) else R2_PREFIX
HELD_SETS = lambda f: f[len(R):].split('/')[0].startswith(HELD_PREFIX)
# Stop before anything is written (2026-12-26, layer-B audit D-20261226-32): while the hold is in force no stored read-out may come from a held set. The rows of
# the tables come from the stored read-outs whatever SETS says, so such a read-out would give a round-2 design a row without pooling and without design
# features, with no error. Since the PI's answer to pending item 98 (2026-12-26, option A) the round-2 sets are among SETS and the hold is off; this stop
# acts only if they are ever taken out again while their read-outs are still in the result folder. A read-out is named <set>__<run folder>__<window>.
_held_ro = sorted(os.path.basename(f) for f in glob.glob(os.path.join(OUT, '*.e0[45].json')) if HELD_PREFIX and os.path.basename(f).startswith(HELD_PREFIX))
if _held_ro: sys.exit(f'HELD SET READ-OUTS: {len(_held_ro)} stored read-outs come from a held round-2 set (first: {_held_ro[0]}) while no round-2 set is among SETS. '
                      'Nothing was written. Put the round-2 sets back into SETS, or move these read-outs out of results/method/split.')
sig, feat = {}, {}
for f in sorted(glob.glob(R + '*/p*/case.json')):
    if HELD_SETS(f) or not valid(f) or 'degr' in f: continue        # degr* rescale E_soft on purpose
    q = pid(f)
    if q: sig.setdefault(q, signature(f))
# design features for the design-level rules (2026-11-04): from any valid al_v2 case.json (the tied evidence of some designs,
# e.g. p050, comes from sets other than the split runs); the cage block, else the mesh name cage_<A|B>_<grad>_<fab>_d<d>.npz
for f in sorted(glob.glob(R + '*/p*/case.json')):
    q = pid(f)
    if not q or q in feat or HELD_SETS(f) or not valid(f): continue
    j = json.load(open(f)); cg = j.get('cage') or {}
    mm = re.match(r'cage_([AB])_([a-z]+)_([a-z]+)_d', os.path.basename((j.get('params') or {}).get('cage_npz', '')))
    if cg.get('gradient') or mm:
        feat[q] = dict(design=cg.get('design') or mm.group(1), gradient=cg.get('gradient') or mm.group(2), fabrication=cg.get('fabrication') or mm.group(3))
groups = {}
for q, s in sig.items(): groups.setdefault(s, []).append(q)
dup = {q: sorted(g) for g in groups.values() if len(g) > 1 for q in g}
for q, g in dup.items():
    for o in g:
        if o == q: continue
        for wn, cands in e04c.get(o, {}).items(): e04c.setdefault(q, {}).setdefault(wn, []).extend(cands)
        if o in e05c:
            e05c.setdefault(q, {'sus': [], 'win': {}})['sus'].extend(e05c[o]['sus'])
            for wn, cands in e05c[o]['win'].items(): e05c[q]['win'].setdefault(wn, []).extend(cands)
# ---- window replacements with provenance (results/method/split/window_replacements.json; PI pending item 72, 2026-12-22 「72 照建議」): a tied window
# slot of ONE design takes the stored read-out of a named independent window in place of every other candidate. p131 extension: the whole-run window is
# unstable by the current read rule; the coverage run TIEDCOV computed the same window as an independent restart of the same model, to the target
# (pending item 34 (b)). Only the listed slot is read from that set. The read-outs must be fresh like every other read-out (item 34 (c)); a design that
# shares its evidence with other ids is refused (the rule is per design).
replaced_windows = {}
_fwr = os.path.join(OUT, 'window_replacements.json')
for _p, _ws in (json.load(open(_fwr)) if os.path.exists(_fwr) else {}).items():
    if _p.startswith('_'): continue
    if _p in dup: sys.exit(f'WINDOW REPLACEMENT REFUSED: {_p} shares its evidence with {dup[_p]}. Nothing was written.')
    for _wn, _x in _ws.items():
        _f4, _f5 = os.path.join(E, _x['e04']), os.path.join(E, _x['e05']); _case = R + _x['case']
        if _wn not in WIN or pid(_case) != _p or not valid(_case): sys.exit(f'WINDOW REPLACEMENT REFUSED: {_p} {_wn} -> {_x["case"]} is not a valid window of this design. Nothing was written.')
        if not (fresh(_f4, 'e04') and fresh(_f5, 'e05')): sys.exit(f'STALE REPLACEMENT READ-OUT: {_x["e04"]} or {_x["e05"]} is older than its read program. Nothing was written.')
        _r4 = json.load(open(_f4))['windows'][_wn]; _r5 = json.load(open(_f5))['windows'][_wn]
        e04c.setdefault(_p, {})[_wn] = [(_r4, _case, -1)]; e05c.setdefault(_p, {'sus': [], 'win': {}})['win'][_wn] = [(_r5, _case, -1)]
        replaced_windows.setdefault(_p, {})[_wn] = dict(source=_x['case'], decision=_x.get('decision'))
best, comp = {}, {}
for p, ws in e04c.items():
    for wn, cands in ws.items():
        # 2026-12-08 (PI pending item 26 = 甲): identical designs pooled under several ids must get the same pick whichever id is listed
        # first, so equal-preference candidates are ordered by value and then by case path (before: the first of equal keys won, i.e. each id
        # its own run). Most conservative = the larger mu_squeeze (the slip-out quantity mu_req_field reads); then larger |M|, then the
        # case path. (Audit D-20261208-13: the first version ordered by |M| only; no window had two different runs at the top tier.)
        r, case, _ = max(cands, key=lambda c: (bool(c[0]['target_reached']), -c[2], c[0].get('mu_squeeze') if c[0].get('mu_squeeze') is not None else float('-inf'),
                                               abs(c[0].get('M_at_target') or 0), c[1]))
        best.setdefault(p, {})[wn] = dict(r, source=os.path.relpath(case, R))
for p, c in e05c.items():
    d = comp.setdefault(p, {'sustained': None, 'windows': {}})
    # 2026-12-08 (PI pending item 26 = 甲): among results of the same preferred run set, the most conservative one (largest sustained
    # compression), then the case path: one design pooled under several ids gets one value and one class.
    if c['sus']: v, case, _ = min(c['sus'], key=lambda x: (x[2], -x[0], x[1])); d['sustained'] = v; d['source'] = os.path.relpath(case, R)
    for wn, cands in c['win'].items():
        cw, case, _ = max(cands, key=lambda x: (bool(x[0]['reached']), -x[2], x[0].get('peak') or 0, x[1])); d['windows'][wn] = dict(cw, source=os.path.relpath(case, R))   # item 26: then the largest peak (most conservative), then the case path

# manual overrides with provenance (results/method/split/manual_overrides.json): designs whose insertion state was evaluated
# from a run outside physio_rot_split2 (e.g. the split v1 insertion run, which is valid: the load-curve bug affected only the windows)
ov = os.path.join(OUT, 'manual_overrides.json')
for p, o in (json.load(open(ov)).items() if os.path.exists(ov) else []):
    d = comp.setdefault(p, {'windows': {}})
    if d.get('sustained') is None and o.get('sustained') is not None: d['sustained'] = o['sustained']; d['source'] = o['source']; d['override_reason'] = o['reason']

# ---- verdict + class (PI 2026-11-01: every non-pass design carries the capability label of its cause, or DESIGN / DECISION) ----
# failed_runs_lastJ.json (e04_rot): [t_last, min J, max soft z-compression %, E_soft, family, run] of insertion runs that
# stopped (negative Jacobians) before any window: the only evidence for designs without an insertion state.
LASTJ = os.path.join(E, 'results/method/e04_rot/failed_runs_lastJ.json')
lastj = {}
for t_, J_, cz_, Es_, fam_, run_ in (json.load(open(LASTJ)) if os.path.exists(LASTJ) else []):
    q = pid('/' + run_)
    if q and (q not in lastj or t_ > lastj[q][0]): lastj[q] = (t_, cz_)
FRICV = os.path.join(E, 'results/method/fric/verdicts.json'); fricv = {k: v for k, v in (json.load(open(FRICV)) if os.path.exists(FRICV) else {}).items() if not k.startswith('_')}
SHEARV = os.path.join(E, 'results/method/fric/e07_verdicts.json'); _sh = json.load(open(SHEARV)) if os.path.exists(SHEARV) else {}
shearv, shear_meta = _sh.get('designs', {}), _sh.get('meta', {})
# PI 2026-12-11 (pending item 42 「依照建議」; PI 2026-12-08 item 20 甲): "stable or settling within 8 cycles" is a necessary condition of PASS.
# Source: results/method/e10/cyc8m03_summary.json (ops/cyc8m03_summary.py; rule of the pre-registration results/method/e10/CYC8M03_PREREGISTRATION.md,
# commit 5f0c025; conclusion audit CYC8M03_CONCLUSION_AUDIT.md). complete + steady / settling -> stays PASS (with notes);
# complete + ratcheting -> DESIGN/cyclic-ratcheting (fail); not complete -> [數值]/cycles-not-computable (open, a numerical problem, not a design fail);
# a PASS design without an 8-cycle record -> [觀測]/cycles-not-run (open: no pass by absence).
CYC8 = os.path.join(E, 'results/method/e10/cyc8m03_summary.json'); cyc8 = json.load(open(CYC8))['designs'] if os.path.exists(CYC8) else {}
# PI pending item 33 (b), applied 2026-12-13 under the standing authorisation (revocable): the compression limits must also hold under REAL friction.
# Source: results/method/fric/compression_under_friction.json (ops/fric_compression.py; rule fixed before the read, platform DECISIONS 2026-12-08 09:59:
# sustained <= 15 % at t 3.5 and both peaks <= 25 % up to the friction evaluation point). holds False (one value over its limit; since 2026-12-23,
# pending item 90, also when the other window has no read-out) -> DESIGN/compression-under-friction (fail);
# holds None (nothing over a limit AND a read-out is missing) or no record -> [觀測]/friction-compression-not-read (open: no pass by absence). ops/fric_compression.py runs BEFORE this
# program in the chain (ops/verdict_chain.sh); it needs only the friction verdicts and the window files.
CUF = os.path.join(E, 'results/method/fric/compression_under_friction.json'); cuf = json.load(open(CUF))['designs'] if os.path.exists(CUF) else {}
# 2026-12-13 08:0x (audit L4): a record older than the friction verdicts it was read for is not used (fric_compression.py must run first; ops/verdict_chain.sh does)
if os.path.exists(CUF) and os.path.exists(FRICV) and os.path.getmtime(CUF) < os.path.getmtime(FRICV):
    sys.exit('STALE RECORD: results/method/fric/compression_under_friction.json is older than results/method/fric/verdicts.json. Nothing was written. Run ops/fric_compression.py (or ops/verdict_chain.sh).')
# PI 2026-12-14 (pending item 45 option (a), 「全部依照建議」): the single-motion any-direction limit 1.0 mm also applies to every 8-cycle peak.
# Source field max_inplane_mm = max hypot(u0, u1) over all flexion and extension peaks (methods/e10_cycles.py). Checked after ratcheting and
# only for complete steady / settling records; a complete record without the field stays open (no pass by absence).
CYC_INPLANE_LIMIT = 1.0
# PI 2026-12-14 (verbatim): 「如果會碰到這種收斂問題的設計都是不合格的設計，那就不需要解決，直接貼不合格標籤，但是如果這個收斂問題是會在合格設計出現，
# 就需要解決並確定數值穩定與正確」. Two consequences for a stopped (incomplete) 8-cycle series of a design that passes the single motion:
#  (1) a peak the run DID compute (a converged state within CYC_PEAK_TOL of the peak time) above the 1.0 mm limit proves the fail whatever the later
#      cycles do -> DESIGN/cyclic-displacement-limit-lowerbound (fail; the stop needs no fix). Peaks of the small-step run CYC8DT count the same.
#  (2) a COMPLETE small-step run of the same checkpoint (CYC8DT, window step 0.005; results/method/e10/cyc8dt_summary.json) replaces the stopped
#      production record only when every peak both runs computed agrees within CYC_AGREE_U = U (0.031 mm, NUM-17): the extension-peak posterior
#      translation of each common cycle (at least CYC_AGREE_MIN) AND the any-direction translation of each common flexion and extension peak
#      (audit D-20261214-16). Otherwise the series stays not computable. The replaced record keeps the production numbers.
#  (3) 2026-12-14 audit D-20261214-12: the CYC8DT pre-registration forbids using that study to change the pass list, and the PI rule asks for
#      confirmed stability before a pass. A replaced record can therefore FAIL a design (computed evidence, conservative), but it cannot PASS one:
#      a design whose only complete in-limit series is a replaced record goes to the open class [數值]/cycles-pass-not-confirmed until an
#      independent replicate of the small-step series agrees (pre-registered separately).
#  (4) audit D-20261214-16: an over-limit peak a stopped record computed counts even when another pooled record is complete.
CYC8DT = os.path.join(E, 'results/method/e10/cyc8dt_summary.json'); cyc8dt = json.load(open(CYC8DT))['designs'] if os.path.exists(CYC8DT) else {}
CYC_PEAK_TOL = 0.05; CYC_AGREE_U = 0.031; CYC_AGREE_MIN = 2
# (3) confirmation: results/method/e10/cyc8dtr.json (ops/cyc8dtr_read.py, pre-registration results/method/e10/CYC8DTR_PREREGISTRATION.md, written
# before the run): designs[q].confirmed is True only for the verdict 通過 (same-input replicate of the small-step series, other thread count, complete,
# same state, every common peak within U, every peak <= 1.0 mm). Only then may a replaced record pass q.
CYC8DTR = os.path.join(E, 'results/method/e10/cyc8dtr.json'); cyc8dtr = json.load(open(CYC8DTR)).get('designs', {}) if os.path.exists(CYC8DTR) else {}
# NUMSTAB (pre-registration results/method/fric/NUMSTAB_PREREGISTRATION.md, read-out ops/numstab.py -> results/method/fric/numstab.json): a PASS design
# whose same-input replicate (other thread count) was not stable (a window or its 8 cycles not computed, or a difference over U) leaves the pass list for
# the open class [數值]/pass-not-reproduced, until a separately pre-registered fix step shows a stable reading. Used only when gate 2 of the read-out passed.
NUMSTAB = os.path.join(E, 'results/method/fric/numstab.json'); _ns = json.load(open(NUMSTAB)) if os.path.exists(NUMSTAB) else {}
numstab_unstable = {q: _ns for q, ok in (_ns.get('design_stable') or {}).items() if ok is False} if _ns.get('gate2_ok') else {}
# CYC8P036 (pre-registration results/method/e10/CYC8P036_PREREGISTRATION.md, written before the runs): the NUMSTAB fix step for p036, two small-step
# 8-cycle runs. confirmed -> the design leaves [數值]/pass-not-reproduced and its 8-cycle record becomes run A, which must meet the 8-cycle gate itself;
# a computed peak (within 0.05 s of the peak time) of either run above 1.0 mm fails the design (FE-802 rule); otherwise it stays open.
FIX8 = os.path.join(E, 'results/method/e10/cyc8p036.json'); _f8 = json.load(open(FIX8)) if os.path.exists(FIX8) else {}
fix8 = {q: dict(x, runs=_f8.get('runs') or {}) for q, x in (_f8.get('designs') or {}).items()}
# CYC8G (pre-registration results/method/e10/CYC8G_PREREGISTRATION.md, PI pending item 68 b; rule written before any read): after the G56 switch-over
# the single-motion verdict of the 45 step-release designs uses process-G windows, so their 8 cycles are rerun from the process-G parent recipe
# (ops/cyc8g_read.py -> results/method/e10/cyc8g.json). For a G56-switched design (a friction window carries g56) with a CYC8G verdict other than
# 無法判定 (its own or an identical design's), that verdict replaces the production-parent 8-cycle rules and the NUMSTAB / CYC8P036 path:
# 通過 -> stays PASS (record run A); 算不出 -> [數值]/cycles-not-computable; 持續累積 -> DESIGN/cyclic-ratcheting; 超過位移限值 -> DESIGN/cyclic-displacement-limit;
# 超過位移限值（下界）-> DESIGN/cyclic-displacement-limit-lowerbound; 不重現 -> [數值]/pass-not-reproduced. Used only when gate 2 of the read-out passed.
cyc8g = {}
for _f8 in ('cyc8g.json', 'cyc8g2.json', 'cyc8g3.json'):   # CYC8G, CYC8G2 (PI pending item 69 甲: p066, p146) and CYC8G3 (PI pending item 72 甲: p131), same method; each file needs its own gate 2
    CYC8G = os.path.join(E, 'results/method/e10', _f8); _c8g = json.load(open(CYC8G)) if os.path.exists(CYC8G) else {}
    if (_c8g.get('gate2') or {}).get('ok'): cyc8g.update({q: dict(x, _pi={'cyc8g2.json': 'PI 2026-12-18 第 69 題甲', 'cyc8g3.json': 'PI 2026-12-22 第 72 題甲'}.get(_f8, 'PI 2026-12-17 第 68 題 (b)')) for q, x in (_c8g.get('designs') or {}).items() if x.get('verdict') not in ('無法判定', '作廢')})
CYC8G_CLASS = {'算不出': ('open', '[數值]/cycles-not-computable'), '持續累積': ('fail', 'DESIGN/cyclic-ratcheting'), '超過位移限值': ('fail', 'DESIGN/cyclic-displacement-limit'),
               '超過位移限值（下界）': ('fail', 'DESIGN/cyclic-displacement-limit-lowerbound'), '不重現': ('open', '[數值]/pass-not-reproduced'),
               '位移未讀': ('open', '[觀測]/cycles-displacement-not-read')}   # 2026-12-18 pre-read correction (QA D-20261218-19 b); a void read-out (作廢, gate 2 failed) changes nothing (D-20261218-16)
# 2026-12-26, a rule of the main line, NOT a decision of the PI (written while pending item 98 option A was carried out; on the sign-off list, audit
# item D-20261226-103; found in the forecast run in a copied tree, before any live run): a round-2 design is run under process G from the start: its
# friction windows come from a round-2 set and carry no g56 mark. Its single-motion verdict uses process-G windows exactly as a G56-switched design's
# does, so the CYC8G verdict of an IDENTICAL design applies to it by the rule that already holds between identical first-round designs. Without this
# line p159 (= p086 = p100 = p142) stood as "8 cycles not run" (open, a candidate for the pass list) while its three identical first-round designs fail
# on p086's computed peaks. A round-2 design with no identical design among the CYC8G read-outs is not touched: it stays "8 cycles not run".
# What follows from it (no design is in either case on 2026-12-26):
#   (1) the rule works in both directions: a round-2 design identical to a design whose CYC8G verdict is 通過 stays on the pass list through that
#       design's 8 cycles, without 8 cycles of its own (its record names the design the 8 cycles belong to);
#   (2) a round-2 design held open by an unstable TIED window is no longer failed by the production-parent 8-cycle record of an identical first-round
#       design (the "F13 step 1" line below; that record belongs to another insertion process), and the CYC8G verdict of an identical design is applied
#       only to a design that otherwise passes; such a design stays open ([數值]/unstable-window).
def g56_switched(q): return any((w or {}).get('g56') or str((w or {}).get('set') or '').startswith(R2_PREFIX) for w in ((fricv.get(q) or {}).get('windows') or {}).values())
def over_limit_peaks(r, src):
    return [dict(pk, source=src) for pk in (r or {}).get('peaks_inplane') or [] if pk['inplane_mm'] > CYC_INPLANE_LIMIT and abs(pk['t_state'] - pk['t_nominal']) <= CYC_PEAK_TOL]
def cycle_record(q):
    r = cyc8.get(q)
    if r is None: return None
    src = 'CYC8M03 ' + q; small = cyc8dt.get(q); replaced = None; lb = over_limit_peaks(r, 'CYC8M03') + (over_limit_peaks(small, 'CYC8DT') if not r['complete'] else [])
    if not r['complete']: lb += over_limit_peaks(cyc8dtr.get(q), 'CYC8DTR')   # computed peaks of the replicate count the same (CYC8DTR pre-registration; audit D-20261214-37)
    if not r['complete'] and small and small.get('complete'):
        a, b = r.get('peak_posterior_mm') or [], small.get('peak_posterior_mm') or []; k = min(len(a), len(b)); dv = [abs(x - y) for x, y in zip(a[:k], b[:k])]
        pa = {(x['cycle'], x['window']): x['inplane_mm'] for x in r.get('peaks_inplane') or [] if abs(x['t_state'] - x['t_nominal']) <= CYC_PEAK_TOL}
        pb = {(x['cycle'], x['window']): x['inplane_mm'] for x in small.get('peaks_inplane') or [] if abs(x['t_state'] - x['t_nominal']) <= CYC_PEAK_TOL}
        di = [abs(pa[key] - pb[key]) for key in sorted(set(pa) & set(pb))]
        replaced = dict(production_t_end=r.get('t_end'), production_peaks_done=r.get('peaks_done'), common_peaks=k, max_abs_diff_mm=round(max(dv), 4) if dv else None,
                        common_inplane_peaks=len(di), max_abs_diff_inplane_mm=round(max(di), 4) if di else None,
                        agree=bool(k >= CYC_AGREE_MIN and max(dv) <= CYC_AGREE_U and len(di) >= CYC_AGREE_MIN and max(di) <= CYC_AGREE_U))
        if replaced['agree']: r = small; src = 'CYC8DT ' + q + ' (window step 0.005; the production run stopped at t %.2f)' % replaced['production_t_end']
    out = dict(source=src, complete=bool(r['complete']), state=r.get('state'), state_reference=r.get('state_reference'), peaks_done=r.get('peaks_done'), t_end=r.get('t_end'),
               peak_posterior_mm=r.get('peak_posterior_mm'), changes_mm=r.get('changes_mm'), last_ratio=r.get('last_ratio'), route=r.get('route'),
               max_inplane_mm=r.get('max_inplane_mm'), over_limit_peaks=lb or None, small_step=replaced)
    if replaced and replaced['agree']: out['confirmed_by_replicate'] = bool((cyc8dtr.get(q) or {}).get('confirmed'))   # CYC8DTR (3)
    if r['complete'] and r.get('peak_posterior_mm'):
        v = r['peak_posterior_mm']; ch = r.get('changes_mm') or []; notes = []
        if v[-1] - v[0] > 0.1 and r.get('state') in ('steady', 'settling'): notes.append(f'8-cycle total posterior drift {v[-1] - v[0]:.3f} mm at the extension peak (the rule reads only the last two changes)')
        if ch and all(x > 0 for x in ch) and r.get('state') == 'steady': notes.append(f'all {len(ch)} cycle-to-cycle changes posterior')
        if r.get('state') == 'settling': notes.append(f'cycle-8 extension-peak posterior translation {v[-1]:.2f} mm (steady-state rule; the distance itself is checked by the 1.0 mm per-cycle-peak limit, PI 2026-12-14 item 45 (a))')
        if r.get('state') == 'ratcheting' and v[-1] < v[0]: notes.append('ratcheting in the ANTERIOR direction (posterior translation decreases)')
        if notes: out['notes'] = notes
    return out
EXCLUDED = {('radial', 'mix'): 'PI 2026-11-04: radial-gradient mixing-nozzle designs excluded at design level (worst in both the frictional dislocation and the interface-shear gates)'}
lists = {'both': [], 'comp_pass_slip_open': [], 'open': [], 'fail': [], 'grey': []}; classes = {}; fcx = []; fgrey = []; scx = []; shear_c = {}   # PI 2026-11-18: shear flag list + per-design records for the shear ranking   # grey (PI 2026-11-10): posterior 0.45-0.55 at the friction read-out - analysis only   # fcx: passes whose friction check exceeded the limit (PI 2026-11-07)
for p in sorted(set(best) | set(comp) | set(lastj)):
    c = comp.setdefault(p, {'sustained': None, 'windows': {}}); b = best.get(p, {})
    # an UNSTABLE window (2026-11-02): spurious states were dropped AND |M| is not monotonic, i.e. the moment collapsed or
    # chattered (p027 extension: 1434 -> spike 1742 -> 992 -> -137 N mm, bone elements inverted). Its states after the collapse
    # are not a lower bound of anything, so it counts neither as reached nor towards a compression fail; the design stays open
    # with the [數值] label until the window is recomputed. A window that merely STOPPED early (ERROR) keeps its lower bound.
    # 2026-11-02 evening: also when the dropped states were the end of the ramp (complete False), i.e. the window died in
    # dynamic residual / chatter before the target (p027 extension after the NUM-14 filter).
    # PI 2026-12-08 (pending item 25 = 甲, rule clarified): a window that REACHED its target moment is not an unstable window even if
    # states were dropped on the way (the read-out sits at the target, bracketed by valid states); the 'and not reached' term below.
    unstable = [w for w, v in c['windows'].items() if (v.get('window_check') or {}).get('n_invalid', 0) > 0
                and not ((v.get('window_check') or {}).get('monotonic', True) and (v.get('window_check') or {}).get('complete', True)) and not v.get('reached')]
    pk = [v.get('peak') for w, v in c['windows'].items() if v.get('peak') is not None and w not in unstable]
    sus = c.get('sustained')                                   # None when the insertion state could not be evaluated
    fail = (sus is not None and sus > SUS) or any(x > PEAK for x in pk)
    reached = all(b.get(w, {}).get('target_reached') for w in WIN)
    c['verdict'] = 'fail' if fail else ('pass' if sus is not None and all(c['windows'].get(w, {}).get('reached') for w in WIN) else 'open')
    if unstable: c['unstable_windows'] = unstable
    if p in replaced_windows: c['window_replacements'] = replaced_windows[p]   # provenance of a replaced slot (item 72)
    if fail:
        lists['fail'].append(p)
        bad = [w for w, v in c['windows'].items() if (v.get('peak') or 0) > PEAK and w not in unstable]
        lb = [w for w in bad if not c['windows'][w].get('reached')]
        c['class'] = 'DESIGN/compression-sustained' if sus is not None and sus > SUS else 'DESIGN/compression-peak' + ('-lowerbound' if lb else '')
        c['reason'] = (f'sustained {sus:.3f} > {SUS}' if sus is not None and sus > SUS else '') + (f' peak > {PEAK} in {bad}' if bad else '') + (f' (lower bound: window(s) {lb} did not reach the target)' if lb else '')
    elif c['verdict'] == 'pass' and reached: lists['both'].append(p); c['class'] = 'PASS'; c['reason'] = ''
    elif c['verdict'] == 'pass':
        lists['comp_pass_slip_open'].append(p); low = [w for w in WIN if not b.get(w, {}).get('target_reached')]
        c['class'] = '[觀測]/amplitude'; c['reason'] = f'compression pass; e04 window(s) {low} below the target moment (R02: never a design verdict)'
    else:
        lists['open'].append(p)
        if sus is None:
            if p in lastj:
                t_, cz_ = lastj[p]
                if t_ >= 3.0 and cz_ > 100 * SUS:              # PI 2026-11-03: a run that stops under the follower load with the soft layer already past the limit FAILS by lower bound
                    c['verdict'] = 'fail'; lists['open'].remove(p); lists['fail'].append(p)
                    c['class'] = 'DESIGN/compression-sustained-lowerbound'; c['reason'] = f'insertion run stopped at t {t_} under the follower load, soft z-compression {cz_:.0f} % > {100 * SUS:.0f} % at the last state: fail by lower bound (PI decision 2026-11-03)'
                else: c['class'] = '[多元]/computability'; c['reason'] = f'insertion run stopped at t {t_} (compression {cz_:.0f} %): not computable in any solve mode'
            else: c['class'] = '[觀測]/integrity'; c['reason'] = 'no insertion state (no e05 result, no failed-run record)' + (f'; rejected: {rejected[p]}' if p in rejected else '')
        else:
            low = [w for w in WIN if not c['windows'].get(w, {}).get('reached') and w not in unstable]
            miss = [w for w in WIN if w not in c['windows']]
            if unstable: c['class'] = '[數值]/unstable-window'; c['reason'] = f'window(s) {unstable}: spurious states dropped and the moment is not monotonic or the ramp did not end in a valid state (contact / element instability); recompute before any verdict'
            elif miss: c['class'] = '[觀測]/integrity'; c['reason'] = f'window(s) {miss} missing' + (f'; rejected: {rejected[p]}' if p in rejected else '')
            else: c['class'] = '[觀測]/amplitude'; c['reason'] = f'window(s) {low} below the target moment (R02: never a design verdict)'
    if p in dup: c['duplicates'] = [q for q in dup[p] if q != p]
    # ---- design-level gates after the tied screening (2026-11-04). Every gate's result is recorded in c['gates'] (evidence is
    # kept even when an earlier gate already decided); the class is the FIRST cause: tied screening (compression, computability)
    # -> radial-mix exclusion (PI 2026-11-04, moved first 2026-11-05) -> gate 4 dislocation under friction (PI 2026-11-03)
    # -> interface shear 3 MPa provisional (PI 2026-11-04). A tied PASS that a friction gate could not evaluate becomes open (no pass by absence).
    fq = feat.get(p, {}); g = c['gates'] = {}
    g['tied_screening'] = dict(verdict=c['verdict'], cls=c['class'])
    # PI 2026-11-03 (T26): identical designs are judged on the union of their evidence. A gate fails if any id of the group fails,
    # else passes if any id passes (it completed both windows); otherwise the design's own record stands.
    def pooled(table):
        grp = [q for q in dup.get(p, [p]) if q in table]
        if not grp: return None
        bad = [q for q in grp if table[q]['verdict'] == 'fail']
        if bad: return dict(table[bad[0]], verdict='fail', reasons=[f'{q}: {x}' for q in bad for x in table[q].get('reasons', [])], pooled=grp)
        grey = [q for q in grp if table[q]['verdict'] == 'grey']            # PI 2026-11-10: fail > grey > pass when ids are pooled
        if grey: return dict(table[grey[0]], verdict='grey', grey=[f'{q}: {x}' for q in grey for x in table[q].get('grey', [])], pooled=grp)
        good = [q for q in grp if table[q]['verdict'] == 'pass']
        if good: return dict(table[good[0]], pooled=grp)
        return dict(table.get(p) or table[grp[0]], pooled=grp)
    fv = pooled(fricv); shv = pooled(shearv)
    g['dislocation_friction'] = dict(verdict=fv['verdict'], reasons=fv.get('reasons', []), open_reason=fv.get('open_reason'), role='check', grey=fv.get('grey'), soft_face_locking=fv.get('soft_face_locking'), numerical_flags=fv.get('numerical_flags'), verdict_source=fv.get('verdict_source'),
                                     fallback={w: x.get('fallback') for w, x in (fv.get('windows') or {}).items() if x.get('fallback')}, insertion_process=fv.get('insertion_process')) if fv else dict(verdict='not run', role='check')   # role check: PI 2026-11-07
    g['interface_shear'] = (dict(verdict=shv['verdict'], role='check', reasons=shv.get('reasons', []), open_reason=shv.get('open_reason'), threshold_MPa=shear_meta.get('threshold_MPa'),
                                 provisional=shear_meta.get('provisional'), shear_p99_at_rom={w: x['shear_p99_at_rom'] for w, x in shv.get('windows', {}).items()})
                            if shv else dict(verdict='not run', role='check'))
    exc = EXCLUDED.get((fq.get('gradient'), fq.get('fabrication')))
    g['design_rule'] = dict(verdict='excluded', reason=exc, gradient=fq.get('gradient'), fabrication=fq.get('fabrication')) if exc else dict(verdict='pass', gradient=fq.get('gradient'), fabrication=fq.get('fabrication'))
    def move(to, cls, reason):
        for k in ('both', 'comp_pass_slip_open', 'open', 'fail', 'grey'):
            if p in lists[k]: lists[k].remove(p)
        lists[to].append(p); c['verdict'] = 'fail' if to == 'fail' else ('pass' if to == 'both' else ('grey' if to == 'grey' else 'open')); c['class'] = cls; c['reason'] = reason
    if c['verdict'] != 'fail':
        # PI 2026-11-05 (item 2): the design-level exclusion is applied FIRST, so an excluded concept is not counted as evidence
        # in the dislocation / shear statistics (before 2026-11-05 it was the last cause: 11 radial-mix designs sat under
        # dislocation-friction and 2 under interface-shear). Gate evidence is still recorded in c['gates'] for every design.
        if exc:
            move('fail', 'DESIGN/radial-mix-excluded', exc)
        # PI 2026-11-07 (decision 1, back to the 2026-10-27 rule): the slip-out verdict is the tied screening's mu_req; the real-friction
        # run is a CHECK that is recorded, not a gate (the 2026-11-03 gate 4 rested on FEBio's stick-point reset, DECISIONS 2026-11-06).
        # A friction run above the dislocation limit is flagged (friction_check_exceeded, provisional) and the design goes on to the
        # shear gate. Before 2026-11-07 these 17 designs were DESIGN/dislocation-friction fails.
        # PI 2026-11-18 「改旗 ＋ 排序；等實測後再定門」: the interface-shear 3 MPa check is a FLAG (c['shear_check'] below) and a ranking key (shear_req),
        # no longer a gate; class DESIGN/interface-shear-provisional retired. The gate returns with the measured PLCL bond strength.
        elif c['verdict'] == 'pass' and p in lists['both']:
            if not fv:
                move('open', '[觀測]/friction-not-run', 'tied screening passed; no frictional run (gate 4 / interface shear not evaluated)')
            elif fv['verdict'] == 'open' and fv.get('soft_face_locking'):
                # PI 2026-11-10 item 2 class (outside the physio-window envelope; the tied mu_req verdict stays in gates.tied_screening). 2026-11-11: renamed from
                # DESIGN/soft-face-locking - the window is not computable under either friction law from the same checkpoint; the soft-face hypothesis is not
                # supported (identical decks p050/p068/p084/p127 differ in the outcome). PI 2026-11-11 (2b): a [數值] (numerical) problem, verdict open, not a design fail
                move('open', '[數值]/not-computable-both-laws', '生理窗口算不出：兩種摩擦律從同一檔點重啟都在評估點前中止 (windows ' + ', '.join(fv['soft_face_locking']) + '); tied mu_req verdict kept in gates.tied_screening; replicates: ' + json.dumps((fv.get('replicates') or {}).get('verdicts')))
            elif fv['verdict'] == 'open':
                move('open', '[多元]/friction-computability' if fv.get('computability') else '[觀測]/friction-window', 'tied screening passed; gate 4: ' + (fv.get('open_reason') or ''))
    # PI 2026-11-18: interface-shear flag (provisional 3 MPa level) + required strength for ranking; never changes the class
    # audit D-20261118-16: the flag verdict follows the pooled (identical-parameter group) evidence, but the required-strength VALUES are the design's own e07
    # read-out whenever it exists (same source as mu_req_field); a design without its own record takes the group representative's value, marked pooled_from.
    _own = shearv.get(p) if isinstance(shearv.get(p), dict) and shearv[p].get('shear_req_p99_MPa') is not None else None
    _srcq = p if _own else next((q for q in (dup.get(p, [p])) if isinstance(shearv.get(q), dict) and shearv[q].get('shear_req_p99_MPa') is not None), None)
    _src = _own or (shearv.get(_srcq) if _srcq else None) or {}
    c['shear_check'] = dict(verdict=('not evaluated' if not shv or shv['verdict'] == 'open' else ('exceeded' if shv['verdict'] == 'fail' else 'within')), threshold_MPa=shear_meta.get('threshold_MPa'), provisional=True,
                            shear_req_p99_MPa=_src.get('shear_req_p99_MPa'), shear_req_max_MPa=_src.get('shear_req_max_MPa'), shear_req_window=_src.get('shear_req_window'), shear_req_complete=_src.get('shear_req_complete'),
                            shear_req_source=('own' if _own else (f'pooled from {_srcq}' if _srcq else None)),
                            reasons=(shv or {}).get('reasons', []), rule='PI 2026-11-18: flag + ranking by shear_req; gate after the bond-strength test')
    if c['shear_check']['verdict'] == 'exceeded': scx.append(p)
    shear_c[p] = c
    if fv and fv['verdict'] == 'fail':
        c['friction_check'] = dict(verdict='exceeded', provisional=True, reasons=fv['reasons'], rule='PI 2026-11-22: a friction fail leaves the pass list (class DESIGN/dislocation-friction)')
        if c['verdict'] == 'pass': fcx.append(p)
        # PI 2026-11-22 (pending item 11, 「其他照建議」): a tied PASS whose real-friction verdict is FAIL (posterior > 0.55 mm or any direction > 1 mm at the
        # evaluation point) is no longer kept in class PASS with a flag (the 2026-11-07 'check, not a gate' rule left the five mu 0.3 fails in the pass list
        # while grey designs were removed from it). The class name is the one used before 2026-11-07.
        if c['verdict'] == 'pass' and p in lists['both']: move('fail', 'DESIGN/dislocation-friction', '真實摩擦判定不通過（後方平移超過 0.55 mm 或任向超過 1 mm）: ' + '; '.join(fv['reasons']))
    elif fv and fv['verdict'] == 'grey':
        # PI 2026-11-10: a friction read-out in the posterior grey zone (0.45-0.55 mm) is recorded as grey - analysis only, never a final design;
        # a tied PASS whose friction check is grey leaves class PASS so that no grey design is counted as a pass
        c['friction_check'] = dict(verdict='grey', note='灰區：僅供分析，不得作為 final design', reasons=fv.get('grey', []), rule='PI 2026-11-10')
        if c['verdict'] == 'pass' and p in lists['both']: move('grey', 'GREY/friction-posterior-0.45-0.55', '灰區：摩擦 run 後方平移 0.45-0.55 mm，僅供分析，不得作為 final design; ' + '; '.join(fv.get('grey', []))); fgrey.append(p)
    # ---- compression under real friction (PI pending item 33 (b), see CUF above). Identical designs are pooled as for the other gates:
    # fail if any id does not hold, else pass if any id holds, else open (no read-out: no pass by absence, as for the 8 cycles).
    grpc = [q for q in dup.get(p, [p]) if q in cuf]
    if grpc:
        x = cuf[p if p in cuf else grpc[0]]; c['compression_under_friction'] = dict(holds=x.get('holds'), sustained=x.get('sustained_fric'), peak=x.get('peak_fric'), pooled=grpc if len(grpc) > 1 else None)
    if c['verdict'] == 'pass' and p in lists['both']:
        nh = [q for q in grpc if cuf[q].get('holds') is False]
        if nh: move('fail', 'DESIGN/compression-under-friction', '真實摩擦下壓縮超過限值（持續 15 % 或峰值 25 %）：' + '; '.join(
            f"{q} 持續 {100 * (cuf[q].get('sustained_fric') or 0):.1f} %、峰值 " + '、'.join(f"{w} {100 * v:.1f} %" for w, v in (cuf[q].get('peak_fric') or {}).items() if v is not None)
            + ''.join(f"；{w} 窗口沒有峰值讀值（一項超過限值即判定，2026-12-23 待決第 90 題）" for w in ('extension', 'flexion') if (cuf[q].get('peak_fric') or {}).get(w) is None) for q in nh))
        elif not any(cuf[q].get('holds') is True for q in grpc):
            move('open', '[觀測]/friction-compression-not-read', '真實摩擦下的壓縮讀值' + ('不完整（' + ', '.join(grpc) + '）' if grpc else '沒有讀（ops/fric_compression.py 沒有這個設計的紀錄）') + '；不以缺席判通過')
    # PI 2026-12-14 (convergence rule, see CYC8DT above): a design held open only by an unstable TIED window fails when its real-friction windows
    # (usable, no read error) already break the compression limits: the unstable window cannot turn that into a pass, so it needs no fix.
    elif c['class'] == '[數值]/unstable-window' and any(cuf[q].get('holds') is False and not cuf[q].get('errors') for q in grpc):
        nh = [q for q in grpc if cuf[q].get('holds') is False and not cuf[q].get('errors')]
        move('fail', 'DESIGN/compression-under-friction', '黏死窗口不穩定（' + c['reason'][:60] + '…），但真實摩擦窗口可用且壓縮已超過限值（持續 15 % 或峰值 25 %；PI 2026-12-14「會碰到這種收斂問題的設計都是不合格的設計，那就不需要解決，直接貼不合格標籤」）：' + '; '.join(
            f"{q} 持續 {100 * (cuf[q].get('sustained_fric') or 0):.1f} %、峰值 " + '、'.join(f"{w} {100 * v:.1f} %" for w, v in (cuf[q].get('peak_fric') or {}).items() if v is not None)
            + ''.join(f"；{w} 窗口沒有峰值讀值（一項超過限值即判定，2026-12-23 待決第 90 題）" for w in ('extension', 'flexion') if (cuf[q].get('peak_fric') or {}).get(w) is None) for q in nh))
    # ---- 8-cycle necessary condition (PI 2026-12-11, see CYC8 above). Identical designs are pooled as for the other gates (PI 2026-11-03, T26):
    # ratcheting if any id ratchets, else meets if any id meets, else not computable. 2026-12-11: no pooled group has a complete member
    # (p077 / p139 and p082 / p088 are all incomplete), so pooling changes no class today.
    grp8 = [q for q in dup.get(p, [p]) if q in cyc8]; recs = {q: cycle_record(q) for q in grp8}
    if recs: c['cycles_8'] = dict(recs[p] if p in recs else recs[grp8[0]], pooled=grp8 if len(grp8) > 1 else None)
    gq8 = [q for q in dup.get(p, [p]) if q in cyc8g] if g56_switched(p) else []; use_g8 = bool(gq8)   # CYC8G (see above)
    # F13 step 1 (2026-12-22; PI 2026-12-14 convergence rule, same reasoning as the compression-under-friction branch above): a design held open only
    # by an unstable TIED window fails when its real-friction 8-cycle record already has a computed peak over 1.0 mm in any direction (item 45 (a)).
    # The friction runs do not use the unstable tied window, and that window cannot turn the fail into a pass, so it needs no fix. Only for a record
    # whose parent is the design's own insertion process (not for a G56-switched design: its production-parent record is superseded, item 68 (b)).
    if c['class'] == '[數值]/unstable-window' and not g56_switched(p) and any(x.get('over_limit_peaks') for x in recs.values()):
        move('fail', 'DESIGN/cyclic-displacement-limit-lowerbound', '黏死窗口不穩定（' + c['reason'][:60] + '…），但真實摩擦的 8 圈運算已算出的峰值中任何方向平移超過 1.0 毫米（PI 2026-12-14 第 45 題 (a)；PI 2026-12-14「會碰到這種收斂問題的設計都是不合格的設計，那就不需要解決，直接貼不合格標籤」）：' +
             '; '.join(f"{q} {pk['source']} 第 {pk['cycle']} 圈{'屈曲' if pk['window'] == 'flexion' else '後伸'}峰值 {pk['inplane_mm']:.2f} mm（8 圈母流程：{x.get('route')}）" for q, x in recs.items() for pk in (x.get('over_limit_peaks') or [])[:1]))
    if c['verdict'] == 'pass' and p in lists['both'] and not use_g8:
        rat = [q for q, x in recs.items() if x['complete'] and x['state'] == 'ratcheting']
        ok8 = [q for q, x in recs.items() if x['complete'] and x['state'] in ('steady', 'settling')]
        if not recs: move('open', '[觀測]/cycles-not-run', '8 圈運算沒有跑（PI 2026-12-08 第 20 題：8 圈內穩定或收斂中是通過的必要條件；不以缺席判通過）')
        elif rat: move('fail', 'DESIGN/cyclic-ratcheting', '8 圈持續累積（CYC8M03，' + ', '.join(rat) + '）：最後兩個逐圈變化不符合「穩定」或「收斂中」' + ('; ' + '; '.join(recs[rat[0]].get('notes', [])) if recs[rat[0]].get('notes') else ''))
        elif ok8 and any((recs[q].get('max_inplane_mm') or 0) > CYC_INPLANE_LIMIT for q in ok8):
            big = [q for q in ok8 if (recs[q].get('max_inplane_mm') or 0) > CYC_INPLANE_LIMIT]
            move('fail', 'DESIGN/cyclic-displacement-limit', '8 圈中任一圈峰值的任何方向平移超過 1.0 毫米（PI 2026-12-14 第 45 題 (a)）：' + ', '.join(f"{q} {recs[q]['max_inplane_mm']:.2f} mm（{recs[q]['state']}；{recs[q]['source'].split(' (')[0]}）" for q in big))
        elif any(x.get('over_limit_peaks') for x in recs.values()):
            move('fail', 'DESIGN/cyclic-displacement-limit-lowerbound', '8 圈沒有算完，但已算出的峰值中任何方向平移已超過 1.0 毫米（PI 2026-12-14 第 45 題 (a)；PI 2026-12-14「會碰到這種收斂問題的設計都是不合格的設計，那就不需要解決，直接貼不合格標籤」）：' +
                 '; '.join(f"{q} {pk['source']} 第 {pk['cycle']} 圈{'屈曲' if pk['window'] == 'flexion' else '後伸'}峰值 {pk['inplane_mm']:.2f} mm" for q, x in recs.items() for pk in (x.get('over_limit_peaks') or [])[:1]))
        elif ok8 and any(recs[q].get('max_inplane_mm') is None for q in ok8):
            move('open', '[觀測]/cycles-displacement-not-read', '8 圈完成，但沒有每圈峰值的任何方向平移讀值（max_inplane_mm）：' + ', '.join(ok8) + '；不以缺席判通過（PI 2026-12-14 第 45 題 (a)）')
        elif ok8 and all((recs[q].get('small_step') or {}).get('agree') and not recs[q].get('confirmed_by_replicate') for q in ok8):
            move('open', '[數值]/cycles-pass-not-confirmed', '8 圈通過的唯一依據是取代停算正式運算的小步長序列（' + ', '.join(f"{q} {recs[q]['source']}" for q in ok8) +
                 '）；CYC8DT 預先註冊不允許用它改通過名單，PI 2026-12-14「需要解決並確定數值穩定與正確」：要等小步長序列的獨立重跑一致才算通過（稽核 D-20261214-12）')
        elif not ok8: move('open', '[數值]/cycles-not-computable', '8 圈算不出（CYC8M03：求解器在第 8 圈前停算，' + ', '.join(f"{q} t {x['t_end']:.2f}、後伸峰值 {x['peaks_done']} 個" for q, x in recs.items()) + '）；數值問題，不是設計失敗')
        else: c['reason'] = (c.get('reason') or '') + '8 圈：' + ', '.join(f"{q} {recs[q]['state']}" for q in ok8) + ''.join('；' + n for q in ok8 for n in recs[q].get('notes', []))
    if c['verdict'] == 'pass' and p in lists['both'] and p in numstab_unstable and not use_g8:   # NUMSTAB (see above); CYC8G supersedes it
        fx = fix8.get(p) or {}; ra = (fx.get('runs') or {}).get('A') or {}
        over = [pk for pk in fx.get('peaks_inplane') or [] if pk['inplane_mm'] > CYC_INPLANE_LIMIT and abs(pk['t_state'] - pk['t_nominal']) <= CYC_PEAK_TOL]
        bad = [f"{x['design']} 8 圈峰值差 {x['max_abs_d_peak']:.4f} mm" for x in numstab_unstable[p].get('cycles') or [] if x.get('design') == p and not x.get('ok')] + \
              [f"{x['design']} {x['window']} {x.get('class')}" for x in numstab_unstable[p].get('windows') or [] if isinstance(x, dict) and x.get('design') == p and not x.get('ok')]
        if over: move('fail', 'DESIGN/cyclic-displacement-limit-lowerbound', '修正步驟 CYC8P036 的小步長 8 圈算出的峰值任何方向平移超過 1.0 毫米（PI 2026-12-14 第 45 題 (a)）：' +
                      f"第 {over[0]['cycle']} 圈{'屈曲' if over[0]['window'] == 'flexion' else '後伸'}峰值 {over[0]['inplane_mm']:.2f} mm")
        elif fx.get('confirmed') and ra.get('state') == 'ratcheting': move('fail', 'DESIGN/cyclic-ratcheting', '修正步驟 CYC8P036 通過重現，但 8 圈紀錄（' + str(fx.get('record')) + '）持續累積')
        elif fx.get('confirmed') and ra.get('state') in ('steady', 'settling') and ra.get('max_inplane_mm') is not None and ra['max_inplane_mm'] <= CYC_INPLANE_LIMIT:
            c['cycles_8_fix'] = dict(source=fx.get('record'), state=ra['state'], max_inplane_mm=ra['max_inplane_mm'], peak_posterior_mm=ra.get('peak_posterior_mm'))
            c['reason'] = (c.get('reason') or '') + '；NUMSTAB 不穩定，修正步驟 CYC8P036 通過：8 圈紀錄改用 ' + str(fx.get('record')) + f"（{ra['state']}，最大 {ra['max_inplane_mm']:.3f} mm）"
        else:
            move('open', '[數值]/pass-not-reproduced', '同輸入換執行緒數重跑不穩定（NUMSTAB，U = 0.031 mm）：' + ('；'.join(bad) or p) +
                 '；PI 2026-12-14「需要解決並確定數值穩定與正確」：要等另一份預先註冊的修正步驟證明讀值穩定才算通過' + (f"（CYC8P036：{fx.get('verdict')}）" if fx else ''))
    if use_g8:   # CYC8G (see above)
        q8 = p if p in gq8 else gq8[0]; x8 = cyc8g[q8]; ra8 = ((x8.get('runs') or {}).get('A') or {})
        c['cycles_8_G'] = dict(source=x8.get('record'), design=q8, verdict=x8['verdict'], state=ra8.get('state'), max_inplane_mm=ra8.get('max_inplane_mm'),
                               peak_posterior_mm=ra8.get('peak_posterior_mm'), comparison=x8.get('comparison'), why=x8.get('why'))
        if c['verdict'] == 'pass' and p in lists['both']:
            if x8['verdict'] == '通過':
                c['reason'] = (c.get('reason') or '') + f"；8 圈（製程 G 母流程，CYC8G {q8}）：{ra8.get('state')}，最大 {(ra8.get('max_inplane_mm') or 0):.3f} mm，同輸入重跑一致"
            else:
                k8 = CYC8G_CLASS.get(x8['verdict'], ('open', '[數值]/cycles-not-computable'))
                move(k8[0], k8[1], f"8 圈（製程 G 母流程，CYC8G {q8}）：{x8['verdict']}" + ('（' + '；'.join(x8.get('why') or []) + '）' if x8.get('why') else '') + '；' + x8['_pi'])
    if fv: c['insertion_process'] = fv.get('insertion_process'); c['window_law'] = {w: x.get('window_law') for w, x in (fv.get('windows') or {}).items()}; c['window_drive'] = {w: x.get('window_drive') for w, x in (fv.get('windows') or {}).items()}   # provenance (PI 2026-11-10 option a; window_drive 2026-11-17)
    if fv and any((x or {}).get('fallback') for x in (fv.get('windows') or {}).values()):
        c['friction_fallback'] = {w: x['fallback'] for w, x in fv['windows'].items() if x.get('fallback')}   # PI 2026-11-10 item 1: production-law read-out + 0.043 mm margin
    classes.setdefault(c['class'], []).append(p)
json.dump(best, open(os.path.join(OUT, 'best_by_design_merged.json'), 'w'), indent=1)
json.dump(comp, open(os.path.join(OUT, 'comp_by_design_merged.json'), 'w'), indent=1)
json.dump(lists, open(os.path.join(OUT, 'verdict_lists_merged.json'), 'w'), indent=1)
shear_ranking = sorted([dict(design=q, shear_req_p99_MPa=c_['shear_check']['shear_req_p99_MPa'], shear_req_max_MPa=c_['shear_check']['shear_req_max_MPa'], complete=c_['shear_check']['shear_req_complete'], source=c_['shear_check'].get('shear_req_source'), flag=c_['shear_check']['verdict'], cls=c_.get('class'), verdict=c_.get('verdict')) for q, c_ in shear_c.items() if c_['shear_check']['shear_req_p99_MPa'] is not None], key=lambda r: (not r['complete'], r['shear_req_p99_MPa']))   # audit D-20261118-14: incomplete (one window only) read-outs rank after the complete ones
PASS_SCOPE = ('通過＝單次動作通過、真實摩擦下壓縮也守住限值（待決第 33 題 (b)，2026-12-13 依授權套用），且 8 圈內穩定或收斂中（PI 2026-12-08 第 20 題甲；PI 2026-12-11 第 42 題套用 CYC8M03 的結果）。'
              '8 圈規則看最後兩個逐圈變化，另外每圈峰值的任何方向平移不得超過 1.0 毫米（PI 2026-12-14 第 45 題 (a)）；摩擦係數 0.3 是採用值。8 圈運算從一步放開的正式母流程起算；G56 切換到製程 G 之後，仍通過的設計會從製程 G 母流程重跑 8 圈（PI 2026-12-17 第 68 題 (b)）。來源 results/method/e10/cyc8m03_summary.json、CYC8M03_CONCLUSION_AUDIT.md')
json.dump(dict(classes=classes, pass_scope_note=PASS_SCOPE, rejected_windows=rejected, friction_check_exceeded=sorted(fcx), friction_grey=sorted(fgrey), shear_check_exceeded=sorted(scx), shear_ranking=shear_ranking, shear_rule='PI 2026-11-18: interface shear 3 MPa = flag + ranking by shear_req (lower required strength first); gate after the bond-strength test', grey_note='GREY/*: 僅供分析，不得作為 final design (PI 2026-11-10)'), open(os.path.join(OUT, 'verdict_classes_merged.json'), 'w'), indent=1)
bo = [p for p in lists['both']]
mu = max((best[p][w]['mu_squeeze'] for p in bo for w in WIN), default=None)
sl = max((best[p][w]['one_face_slip_bound_mm'] for p in bo for w in WIN), default=None)
print(f'{len(wds)} windows ({sum(rc)} with errors); ' + ', '.join(f'{k} {len(v)}' for k, v in lists.items()) + f'; both: max mu {mu}, max slip {sl} mm')
print('classes: ' + ', '.join(f'{k} {len(v)}' for k, v in sorted(classes.items())) + f'; rejected windows: {sum(len(v) for v in rejected.values())}')
