"""Evaluator entry of the round-2 design evolution: one design description in, one evaluation record out, two solver backends.

Why this file exists (PI 2026-12-23: set the design evolution up end to end and confirm that its input / output joins FEBio + cuDSS
and gpufe without hand work). Before, every stage existed (proposal program, Geometry Compiler, the platform's new-design runner,
lanes, verdict programs, the gpufe window runner) but each handed its files to the next by hand. This program is the one joint:

  proposals.json + case_ids.json --designs-->  one design.json per design (the input of the platform runner h63)
  design.json                    --build---->  case dirs with deck, params, preflight (h63 build / build-tied; CPU only)
  window case dir                --gpufe---->  the same deck solved by gpufe; its output laid out as a case dir
  window case dir (either code)  --read----->  one evaluation record (JSON, schema below)

The two backends take the SAME deck (w_<window>/case.feb of the window case dir that h47 builds) and give the SAME file layout
(case.xplt, C3pot.txt, cage_nodes.txt, C4_endplate_nodes.txt beside case.feb, physio_schedule.json, cage_elems.npz), so ONE read-out
program (methods/e04_dislocation.py and the intact-range function of ops/fric_compare.py, taken from its source, not copied) reads
both. FEBio + cuDSS continues from the insertion checkpoint (restart.feb); gpufe has no checkpoint reader and solves the whole deck
from t 0.

Rules that this program keeps (it decides nothing itself):
  - R04: a gpufe record is for the I/O check and for screening studies only. It carries use = 'not for ranking, not for a verdict'
    and no program of the verdict chain reads the folder it is written to.
  - A record of this program is NOT a verdict for FEBio either: the verdict comes from the verdict chain (ops/verdict_chain.sh)
    after the new sets are added to its lists. The 'screen' block applies the same limits to one window so that a round can be
    followed while it runs.
  - Case ids come only from results/round2/case_ids.json (ops/alloc_case_ids.py); test ids p900-p999 only in test sets.
  - Nothing here starts FEBio. The gpufe run is started by ops/r2_gpufe_lane.sh, the FEBio runs by ops/r2_lane.sh.

Evaluation record (schema r2-eval-1), one file per (case, window, backend) in results/round2/eval/<batch>/:
  schema, written, batch, case (pNNN), design, height_mm, window, backend ('febio_cudss' | 'gpufe'), use,
  status   'read' (an evaluation point was reached) | 'no_evaluation_point' | 'not_finished' | 'read_error'
  readout  eval_point ('1.5Nm' | 'ROM' | null), post_mm (signed posterior translation of the cage against C4, + = toward the cord),
           u_h_mm (in-plane translation, any direction), target_reached, M_at_target, rom_reached, rot_max_deg,
           mu_squeeze_from_tractions, window_check (integrity block of e04)
  screen   limits (taken from ops/fric_compare.py) and label: within_limits | grey | exceeds | no_evaluation_point
  timing   solve_wall_s (solver's own record), read_s (this read-out), with their sources
  provenance  case dir, deck sha256, solver record files, code hashes

usage: python ops/r2_eval.py contract
       python ops/r2_eval.py designs <proposals.json> --batch NAME --out DIR [--genes '{"E_hard":..,"E_soft":..,"theta":..}']
       python ops/r2_eval.py build <design.json> --set NAME [--tied-stage tied_prerun|tied_split] [h63 options ...]
       python ops/r2_eval.py gpufe-case <window case dir> <gpufe run tag> <out dir>
       python ops/r2_eval.py read <window dir> --backend febio_cudss|gpufe --case pNNN --window NAME --batch NAME [--design D --height H] [--solver-record FILE]
"""
import os, sys, json, time, ast, hashlib, subprocess, argparse, glob, shutil

EVO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAT = os.path.join(os.path.dirname(EVO), 'biocage_simulation_test_oct2026')
H63 = os.path.join(PLAT, 'scripts/5_compute/h63_new_design_runner.py')
CASE_IDS = os.path.join(EVO, 'results/round2/case_ids.json')
EVAL = os.path.join(EVO, 'results/round2/eval')
GPUFE_OUT = os.path.join(EVO, 'results/gpufe_verify/v2')                    # where gpufe/verify/v20_window.py writes (its own constant)
SCHEMA = 'r2-eval-1'
USE = dict(febio_cudss='standalone read-out of one window: not a verdict (the verdict chain gives the verdict once the set is in its lists)',
           gpufe='I/O check and screening study only: restriction R04, not for ranking, not for a verdict')
GPUFE_FILES = ('case.xplt', 'C3pot.txt', 'cage_nodes.txt', 'C4_endplate_nodes.txt', 'drive.txt')   # what a gpufe run writes in place of the FEBio output
FEBIO_OUTPUT = GPUFE_FILES + ('push_reaction.txt', 'case.log', 'case.dmp')                          # never linked from a FEBio case dir into a gpufe case dir


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()


def dump(obj, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True); tmp = path + '.tmp'
    json.dump(obj, open(tmp, 'w'), indent=1, ensure_ascii=False); os.replace(tmp, path); return path


# ---- designs: proposal rows -> design.json files of the platform runner ---------------------------------------------------------
def design_of(p, rows, genes_default=None):
    """One proposal row (ops/propose_round.py form; arms B / R / audit carry 'spec_file' instead of 'family') and its id rows -> design.json.
    A proposal with runs at both recipe heights is a normal design. A proposal with ONE run (a replicate deck of arm A, an ablation twin of
    arm B) names its height in heights_mm with a reason, as the runner asks for anything that is not the two-height recipe."""
    ids = {f"{float(r['height_mm']):g}": r['id'] for r in rows}; hs = [float(r['height_mm']) for r in p['runs']]
    missing = [h for h in hs if f'{h:g}' not in ids]
    if missing: raise SystemExit(f"design {p['id']}: no case id for height(s) {missing} in {os.path.relpath(CASE_IDS, EVO)} (run ops/alloc_case_ids.py --write first)")
    genes = {k: p.get(src) for k, src in (('E_hard', 'E_hard_MPa'), ('E_soft', 'E_soft_MPa'), ('theta', 'theta'))}
    if any(v is None for v in genes.values()):
        if not genes_default: raise SystemExit(f"design {p['id']}: no material genes in the proposal and no --genes default (grammar designs carry shape only)")
        genes = dict(genes_default)
    if p.get('spec_file'): geo = dict(kind='compiled', spec=os.path.abspath(p['spec_file']), base_family=p.get('base_family', 'axial_mix'))
    else: geo = dict(kind='family', family=p['family'])
    D = dict(design=p['id'], source=f"{p.get('source')}: {p.get('why', '')}".strip(': '), arm=p.get('arm'), geometry=geo, genes=genes, case_ids={f'{h:g}': ids[f'{h:g}'] for h in hs})
    if sorted(hs, reverse=True) != [0.8, 0.5]:
        D['heights_mm'] = hs
        D['heights_reason'] = (f"replicate deck of {p.get('replicate_of')} (noise monitor of arm A)" if p.get('source') == 'replicate'
                               else p.get('single_height_reason') or 'one height only: ' + str(p['runs'][0].get('role')))
    return D


def designs(proposals_file, batch, out_dir, genes_default=None):
    props = json.load(open(proposals_file))['proposals']; table = json.load(open(CASE_IDS)); out = []
    for p in props:
        rows = [r for r in table['rows'] if r['batch'] == batch and r['design'] == p['id']]
        out.append(dump(design_of(p, rows, genes_default), os.path.join(out_dir, p['id'] + '.design.json')))
    return out


# ---- build: the platform runner, unchanged, as a subprocess -------------------------------------------------------------------------
def build(design_file, set_name, tied_stage=None, extra=()):
    cmd = [sys.executable, H63, 'build-tied' if tied_stage else 'build', os.path.abspath(design_file), '--set', set_name] + (['--stage', tied_stage] if tied_stage else []) + list(extra)
    t0 = time.time(); r = subprocess.run(cmd, cwd=PLAT, capture_output=True, text=True)
    D = json.load(open(design_file)); reps = sorted(glob.glob(os.path.join(PLAT, 'human_study/al_v2', set_name, D['design'] + (f'_{tied_stage}_*_runner_report.json' if tied_stage else '_runner_report.json'))), key=os.path.getmtime)
    return dict(returncode=r.returncode, seconds=round(time.time() - t0, 1), report=reps[-1] if reps else None, tail=(r.stdout + r.stderr).strip().splitlines()[-12:])


# ---- gpufe: lay a gpufe run out as a case dir ---------------------------------------------------------------------------------------
def gpufe_case(window_dir, tag, out_dir):
    """<out_dir> = the input files of the FEBio window case dir (links) + the output files of the gpufe run <tag> (links). The FEBio output of
    the source dir, if it has any, is never linked: a record made from this folder holds gpufe numbers only (checked in read())."""
    run = os.path.join(GPUFE_OUT, 'runs', tag)
    if not os.path.exists(os.path.join(run, 'case.xplt')): raise SystemExit(f'gpufe run {tag}: no case.xplt in {run} (run ops/r2_gpufe_lane.sh; the plot file needs plot=1)')
    shutil.rmtree(out_dir, ignore_errors=True); os.makedirs(out_dir)
    for f in sorted(os.listdir(window_dir)):
        s = os.path.join(window_dir, f)
        if f in FEBIO_OUTPUT or f.startswith(('restart', 'stderr')) or os.path.isdir(s): continue
        os.symlink(os.path.realpath(s), os.path.join(out_dir, f))
    linked = []
    for f in GPUFE_FILES:
        if os.path.exists(os.path.join(run, f)): os.symlink(os.path.join(run, f), os.path.join(out_dir, f)); linked.append(f)
    dump(dict(backend='gpufe', tag=tag, source_window_dir=os.path.abspath(window_dir), gpufe_run_dir=run, gpufe_files=linked, use=USE['gpufe'], made=time.strftime('%Y-%m-%d %H:%M:%S')),
         os.path.join(out_dir, 'R2_GPUFE_CASE.json'))
    return out_dir


# ---- read: one window -> one evaluation record ----------------------------------------------------------------------------------------
def fric_compare_parts():
    """INTACT, the limits and at_intact_rom() taken from the source of ops/fric_compare.py (a script that works at import time, so it is
    not imported): the bodies are the production bodies. Returns (namespace, sha256 of the source)."""
    src_file = os.path.join(EVO, 'ops/fric_compare.py'); src = open(src_file).read(); tree = ast.parse(src)
    want = {'INTACT', 'at_intact_rom', 'LIM_ANY', 'LIM_POST', 'GREY_LO', 'GREY_HI', 'BOUNDARY'}; body = []; found = set()
    for n in tree.body:
        if isinstance(n, ast.FunctionDef) and n.name in want: body.append(n); found.add(n.name)
        elif isinstance(n, ast.Assign):
            names = {e.id for t in n.targets for e in ([t] if isinstance(t, ast.Name) else getattr(t, 'elts', [])) if isinstance(e, ast.Name)}
            if names and names <= want: body.append(n); found |= names
    if found != want: raise SystemExit(f'ops/fric_compare.py no longer defines {sorted(want - found)}: the read-out of r2_eval.py must follow it')
    sys.path[:0] = [os.path.join(EVO, 'methods'), os.path.join(EVO, 'common')]
    import numpy as np, e03_mu_req as e3, e04_dislocation as e4
    ns = dict(np=np, e3=e3, e4=e4, json=json, os=os); exec(compile(ast.Module(body=body, type_ignores=[]), src_file, 'exec'), ns)
    return ns, sha(src_file)


def screen(ns, post, uh):
    lim = dict(any_direction_mm=ns['LIM_ANY'], posterior_mm=ns['LIM_POST'], grey_mm=[ns['GREY_LO'], ns['GREY_HI']], boundary_mm=ns['BOUNDARY'], source='ops/fric_compare.py')
    if post is None or uh is None: return dict(limits=lim, label='no_evaluation_point')
    label = 'exceeds' if (uh > ns['LIM_ANY'] or post > ns['GREY_HI']) else 'grey' if post >= ns['GREY_LO'] else 'within_limits'
    return dict(limits=lim, label=label, note='one window, standalone: the class of a design needs both windows, the tied screening and the verdict chain')


def read(window_dir, backend, case, window, batch, design=None, height=None, solver_record=None, out=None):
    t0 = time.time(); window_dir = os.path.abspath(window_dir); ns, fc_sha = fric_compare_parts(); e04 = os.path.join(EVO, 'methods/e04_dislocation.py')
    rec = dict(schema=SCHEMA, written=time.strftime('%Y-%m-%d %H:%M:%S'), batch=batch, case=case, design=design, height_mm=height, window=window, backend=backend, use=USE[backend],
               status=None, readout={}, screen=None, timing={}, provenance=dict(window_dir=window_dir, code={'methods/e04_dislocation.py': sha(e04), 'ops/fric_compare.py': fc_sha, 'ops/r2_eval.py': sha(os.path.abspath(__file__))}))
    out = os.path.abspath(out or os.path.join(EVAL, batch, f'{case}_{window}_{backend}.json')); os.makedirs(os.path.dirname(out), exist_ok=True)
    marker = os.path.join(window_dir, 'R2_GPUFE_CASE.json')
    if backend == 'gpufe':
        if not os.path.exists(marker): raise SystemExit(f'{window_dir} is not a gpufe case dir (no R2_GPUFE_CASE.json): build it with `r2_eval.py gpufe-case`')
        foreign = [f for f in GPUFE_FILES if os.path.exists(os.path.join(window_dir, f)) and not os.path.realpath(os.path.join(window_dir, f)).startswith(os.path.realpath(GPUFE_OUT))]
        if foreign: raise SystemExit(f'gpufe case dir {window_dir} holds output that is not from a gpufe run: {foreign}')
        rec['provenance']['gpufe_case'] = json.load(open(marker))
    elif os.path.exists(marker): raise SystemExit(f'{window_dir} is a gpufe case dir: read it with --backend gpufe')
    deck = os.path.join(window_dir, 'case.feb')
    if os.path.exists(deck): rec['provenance']['deck_sha256'] = sha(deck)
    if solver_record and os.path.exists(solver_record):
        s = json.load(open(solver_record)); rec['provenance']['solver_record'] = os.path.abspath(solver_record)
        if backend == 'gpufe':
            rec['timing'].update(solve_wall_s=round(s.get('total_wall_s') or s.get('wall_s') or 0, 1), solver_setup_s=round(s.get('setup_s') or 0, 1), solve_source='gpufe run report: whole deck from t 0')
            rec['provenance'].update(gpufe_stop=s.get('stop'), gpufe_t_end=s.get('t_end'), gpufe_git=s['prov'].get('git'), gpufe_tree_dirty=s['prov'].get('dirty_gpufe'), gpufe_opts=s['prov'].get('opts'), gpu=s['prov'].get('gpu'), counts=s.get('counts'))
            finished = s.get('stop') == 'finished'
        else:
            rec['timing'].update(solve_wall_s=s.get('wall_s'), solve_source='resources file of the window run: window only, from the insertion checkpoint'); rec['provenance'].update(gpu=s.get('gpu'), cores=s.get('cores'), febio_normal_end=s.get('normal'))
            finished = bool(s.get('normal'))
    else: finished = None
    if not os.path.exists(os.path.join(window_dir, 'case.xplt')):
        rec['status'] = 'not_finished'; rec['screen'] = screen(ns, None, None); rec['timing']['read_s'] = round(time.time() - t0, 1); return dump(rec, out), rec
    tmp = out + '.e04.json'
    r = subprocess.run(['timeout', '1500', sys.executable, e04, window_dir, tmp], capture_output=True, text=True, env=dict(os.environ, OMP_NUM_THREADS='2', MKL_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2'))
    if r.returncode or not os.path.exists(tmp):
        rec['status'] = 'read_error'; rec['readout'] = dict(error=(r.stderr or r.stdout)[-600:]); rec['screen'] = screen(ns, None, None); rec['timing']['read_s'] = round(time.time() - t0, 1); return dump(rec, out), rec
    w = json.load(open(tmp))['windows'].get(window)
    if not isinstance(w, dict):
        rec['status'] = 'no_evaluation_point'; rec['readout'] = dict(note=w); rec['screen'] = screen(ns, None, None); rec['timing']['read_s'] = round(time.time() - t0, 1); return dump(rec, out), rec
    u = w['cage_translation_tied_mm']; ro = dict(target_reached=bool(w['target_reached']), M_at_target=w['M_at_target'], t=w['t'], mu_squeeze_from_tractions=w['mu_squeeze'], window_check=w.get('window_check'),
                                                  u_h_at_1p5Nm=float((u[0] ** 2 + u[1] ** 2) ** 0.5), post_at_1p5Nm=float(-u[0]))
    try: ro.update(ns['at_intact_rom'](window_dir, window))
    except Exception as ex: ro['rom_error'] = str(ex)[:200]
    if ro['target_reached']: ro.update(eval_point='1.5Nm', post_mm=ro['post_at_1p5Nm'], u_h_mm=ro['u_h_at_1p5Nm'])      # the rule of fric_compare._ev: the 1.5 N m state when the window carries that moment,
    elif ro.get('rom_reached'): ro.update(eval_point='ROM', post_mm=ro['post_at_rom'], u_h_mm=ro['u_h_at_rom'])          # otherwise the state where the segment reaches the intact range of motion
    else: ro.update(eval_point=None, post_mm=None, u_h_mm=None)
    rec['readout'] = ro; rec['status'] = 'read' if ro['eval_point'] else 'no_evaluation_point'; rec['screen'] = screen(ns, ro['post_mm'], ro['u_h_mm'])
    if finished is False: rec['solver_note'] = 'the solver record says the run did not end normally; the read-out uses the states it reached'
    rec['provenance']['e04_file'] = os.path.relpath(tmp, EVO); rec['timing']['read_s'] = round(time.time() - t0, 1)
    return dump(rec, out), rec


CONTRACT = dict(
    schema=SCHEMA,
    design_in='design.json of scripts/5_compute/h63_new_design_runner.py: design, source, geometry {kind family | compiled}, genes {E_hard, E_soft, theta}, case_ids {height: pNNN}',
    deck='the window case dir built by scripts/5_compute/h47_restart_pilot.py build: w_<window>/case.feb (whole deck), restart.feb (FEBio only), physio_schedule.json, cage_elems.npz, case.json',
    backends=dict(febio_cudss=dict(start='ops/r2_lane.sh (tmux lane; wait_quota.sh; placeholder in gpusched)', solves='restart.feb from the insertion checkpoint', threads=6, use=USE['febio_cudss']),
                  gpufe=dict(start='ops/r2_gpufe_lane.sh (gpufe/verify/v20_window.py plot=1)', solves='w_<window>/case.feb from t 0', threads=2, use=USE['gpufe'],
                             limits=['tied decks of new designs diverge on gpufe with shipped settings (4 of 4, verification item V5 / V6): friction windows only',
                                     'verification plan section 8 not met: restriction R04'])),
    output_files=list(GPUFE_FILES[:4]) + ['drive.txt (joint-driven windows only)'],
    readout='methods/e04_dislocation.py + at_intact_rom() of ops/fric_compare.py',
    record='results/round2/eval/<batch>/<pNNN>_<window>_<backend>.json')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0]); sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('contract')
    a = sub.add_parser('designs'); a.add_argument('proposals'); a.add_argument('--batch', required=True); a.add_argument('--out', required=True); a.add_argument('--genes')
    a = sub.add_parser('build'); a.add_argument('design'); a.add_argument('--set', required=True); a.add_argument('--tied-stage'); a.add_argument('extra', nargs='*')
    a = sub.add_parser('gpufe-case'); a.add_argument('window_dir'); a.add_argument('tag'); a.add_argument('out')
    a = sub.add_parser('read'); a.add_argument('window_dir'); a.add_argument('--backend', required=True, choices=sorted(USE)); a.add_argument('--case', required=True); a.add_argument('--window', required=True)
    a.add_argument('--batch', required=True); a.add_argument('--design'); a.add_argument('--height', type=float); a.add_argument('--solver-record'); a.add_argument('--out')
    A = ap.parse_args()
    if A.cmd == 'contract': print(json.dumps(CONTRACT, indent=1))
    elif A.cmd == 'designs':
        for f in designs(A.proposals, A.batch, A.out, json.loads(A.genes) if A.genes else None): print(f)
    elif A.cmd == 'build':
        r = build(A.design, A.set, A.tied_stage, A.extra); print('\n'.join(r['tail'])); print(json.dumps({k: v for k, v in r.items() if k != 'tail'})); sys.exit(r['returncode'])
    elif A.cmd == 'gpufe-case': print(gpufe_case(A.window_dir, A.tag, A.out))
    else:
        f, rec = read(A.window_dir, A.backend, A.case, A.window, A.batch, A.design, A.height, A.solver_record, A.out)
        print(json.dumps(dict(file=os.path.relpath(f, EVO), status=rec['status'], backend=rec['backend'], readout={k: rec['readout'].get(k) for k in ('eval_point', 'post_mm', 'u_h_mm', 'target_reached', 'rom_reached')},
                              screen=rec['screen']['label'], timing=rec['timing']), indent=1))
