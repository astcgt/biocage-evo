"""Build the public repository FEBio_all_on_GPU (the gpufe solver, its checks and its verification harness) from the
COMMITTED state of this repository. Never reads the working tree of gpufe/ (other work lines change files there).

usage: python publish/febio_all_on_gpu/export.py <destination working tree> [commit, default HEAD]
The destination keeps its .git; every other file is replaced. Writes EXPORT_MANIFEST.json (source commit, every file,
every change made on export and why, files withheld). Exit 1 when a check fails:
  - a patch rule did not apply exactly once (the source changed: review the rule),
  - an exported JSON report differs from its source in anything but path strings,
  - the trace scan finds a server path, an e-mail address, or tool / assistant names.
"""
import os, re, sys, json, shutil, subprocess, hashlib

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
DEST = os.path.abspath(sys.argv[1]); REV = sys.argv[2] if len(sys.argv) > 2 else 'HEAD'
git = lambda *a: subprocess.run(['git', '-C', ROOT, *a], capture_output=True, check=True).stdout
COMMIT = git('rev-parse', '--short', REV).decode().strip()
TRACKED = git('ls-tree', '-r', '--name-only', REV).decode().split('\n')
show = lambda p: git('show', f'{REV}:{p}')

# ---------------------------------------------------------------- what goes out
# Withheld in version 1: findings about FEBio that wait for the PI (pending items 53 and 57: restart re-tie, auto-penalty
# modulus), the V20 tied-cage item that rests on them, and a file another work line is changing.
WITHHELD = {
    'gpufe/verify/v20_febio_restart_tie.py': 'FEBio finding not yet released (restart of tied contact)',
    'gpufe/verify/v20_autopen_check.py': 'FEBio finding not yet released (auto-penalty modulus)',
    'gpufe/verify/v17g_hold_restart.py': 'being changed by another work line',
}
WITHHELD_PREFIX = ('gpufe/verify/v20', 'results/gpufe_verify/v2/GPUFE_V20')     # all V20 programs and records
STUDY_BOUND = []                                                                   # filled below: need the private study model
SRC = [p for p in TRACKED if p.startswith('gpufe/') and p.endswith(('.py', '.sh'))]
SRC += ['common/xplt.py', 'docs/GPUFE_VERIFICATION_PLAN.md', 'results/gpufe_verify/status.json']
SRC += ['work/agents/verifier/v07_stick_creep.py']                     # block deck of V12 / V17e-h, shipped as gpufe/verify/block_deck_v07.py
RENAME = {'work/agents/verifier/v07_stick_creep.py': 'gpufe/verify/block_deck_v07.py'}
SRC += [p for p in TRACKED if re.fullmatch(r'results/gpufe_verify/v2/GPUFE_\w+_(PREREGISTRATION|CONCLUSION_AUDIT)\.md', p)]
SRC += [p for p in TRACKED if re.fullmatch(r'results/gpufe_verify/gate1[b-e]?/gate1[b-e]?_report\.json', p)]
SRC += [p for p in TRACKED if re.fullmatch(r'results/gpufe_verify/v2/v1[1256]_reg_\w+\.json', p)]
withheld = {p: WITHHELD.get(p, 'V20 item: rests on FEBio findings not yet released') for p in SRC
            if p in WITHHELD or p.startswith(WITHHELD_PREFIX)}
SRC = [p for p in SRC if p not in withheld]

# ---------------------------------------------------------------- changes made on export (each must apply exactly once)
SERVER_ROOT = os.path.dirname(ROOT) + '/'                                       # the folder that holds this repository and its siblings
PATCH = {
    'gpufe/paths.py': [(
        "CFG = json.load(open(os.path.join(ROOT, 'config.json')))\nFEBIO, MKL = CFG['febio_bin'], CFG['mkl_lib']",
        "_c = os.path.join(ROOT, 'config.json')\nCFG = json.load(open(_c)) if os.path.exists(_c) else {}          # copy config.example.json\n"
        "FEBIO = os.environ.get('FEBIO_BIN', CFG.get('febio_bin', 'febio4'))                  # FEBio 4 binary: only the comparison checks need it\n"
        "MKL = os.environ.get('MKL_LIB', CFG.get('mkl_lib', ''))                             # library path FEBio needs at run time (may be empty)",
        'no absolute server paths: FEBio binary and library path from config.json or the environment')],
    'gpufe/verify/prov.py': [(
        "OLD = os.path.join(os.path.dirname(ROOT), 'biocage_simulation_test_oct2026'); AL = os.path.join(OLD, 'human_study/al_v2')",
        "OLD = os.environ.get('GPUFE_STUDY_ROOT', os.path.join(os.path.dirname(ROOT), 'study'))   # private study models: not in this repository\n"
        "AL = os.path.join(OLD, 'human_study/al_v2')",
        'the study models are private: their location comes from GPUFE_STUDY_ROOT')],
    'gpufe/verify/regrun.sh': [
        ("FOREIGN=${REGRUN_FOREIGN:-gpufe/verify/v17g_hold_restart.py}", "FOREIGN=${REGRUN_FOREIGN:-}",
         'no file of another work line in the public copy'),
        ('preflight "$SCRIPT" > "$LOG/$NAME.preflight.txt" 2>&1; grep -q "不通過 0 支" "$LOG/$NAME.preflight.txt" || { echo "REFUSED: preflight of $SCRIPT did not pass, see $LOG/$NAME.preflight.txt"; exit 3; }',
         'if [ -n "${PREFLIGHT_CMD:-}" ]; then                                   # optional load check of the script before the run\n'
         '  $PREFLIGHT_CMD "$SCRIPT" > "$LOG/$NAME.preflight.txt" 2>&1 || { echo "REFUSED: $PREFLIGHT_CMD $SCRIPT failed, see $LOG/$NAME.preflight.txt"; exit 3; }\n'
         'else echo "no PREFLIGHT_CMD set: load check skipped" > "$LOG/$NAME.preflight.txt"; fi',
         'the load-check tool of the original server is not part of this repository; PREFLIGHT_CMD plugs in your own'),
        ('/opt/tljh/user/bin/python3 "$SCRIPT"', '${PYTHON:-python3} "$SCRIPT"', 'interpreter from $PYTHON')],
    'gpufe/gate1_patch.py': [(
        "    # spring: ligament curve (smooth), two nodes stretched by the affine map\n    root = ",
        "    # spring: ligament curve (smooth), two nodes stretched by the affine map; the curve comes from the private study model\n"
        "    if not os.path.exists(LIG_LC): print('spring_smooth: SKIPPED (study model not present)'); root = None\n    else: root = ",
        'the ligament load curve is study data: the case is skipped when the model is absent'), (
        "    lc9 = [lc for lc in root.find('LoadData') if lc.get('id') == '9'][0]\n    pts = ''.join(f'<point>{p.text}</point>' for p in lc9.findall('point'))\n"
        "    Xs = np.array([[0, 0, 0], [3.0, 1.0, 12.0], [1.0, -2.0, 0.5], [4.0, 0.0, 9.0]])\n"
        "    cases.append(run_case('spring_smooth', Xs, np.zeros((0, 4), int), 'tet4', neo,\n"
        "                          lc_extra=f'<loadcurve id=\"2\" type=\"smooth\">{pts}</loadcurve>', springs=[(0, 1), (2, 3)]))",
        "    if root is not None:\n"
        "        lc9 = [lc for lc in root.find('LoadData') if lc.get('id') == '9'][0]\n        pts = ''.join(f'<point>{p.text}</point>' for p in lc9.findall('point'))\n"
        "        Xs = np.array([[0, 0, 0], [3.0, 1.0, 12.0], [1.0, -2.0, 0.5], [4.0, 0.0, 9.0]])\n"
        "        cases.append(run_case('spring_smooth', Xs, np.zeros((0, 4), int), 'tet4', neo,\n"
        "                              lc_extra=f'<loadcurve id=\"2\" type=\"smooth\">{pts}</loadcurve>', springs=[(0, 1), (2, 3)]))",
        'same')],
    'gpufe/solver.py': [(
        "'febio' takes what FEContactInterface::AutoPenalty computes: tens4ds::inverse() inverts the 6 x 6 matrix\n"
        "        of the stiffness components and stores the result as tensor components, so the three shear entries of n n count twice\n"
        "        each (1 / E_n = 1 / E + (3 / G) (nx^2 ny^2 + ny^2 nz^2 + nz^2 nx^2) for an isotropic material). The two forms are equal\n"
        "        only for a facet normal along a global axis; at a tilt of 38 degrees the FEBio penalty of the cage face is 0.33 times\n"
        "        the exact one.",
        "'febio' reproduces the modulus that FEContactInterface::AutoPenalty\n"
        "        computes (see the code below). The two forms are equal for a facet normal along a global axis.",
        'FEBio finding not yet released (auto-penalty modulus): explanation removed, code unchanged')],
    'gpufe/verify/v16_anchor_rule.py': [(
        "os.path.join(OLD, 'third_party/FEBio/cbuild_fric/bin/febio4')",
        "os.environ.get('FEBIO_STICKMEM_BIN', os.path.join(OLD, 'third_party/FEBio/cbuild_fric/bin/febio4'))",
        'FEBio build with the stick-memory patch (GPU-FEBio-Converger) from FEBIO_STICKMEM_BIN')],
    'gpufe/verify/v16_stickmem_hold_facts.py': [(
        "PB = os.path.join(OLD, 'third_party/FEBio/cbuild_fric/bin/febio4')",
        "PB = os.environ.get('FEBIO_STICKMEM_BIN', os.path.join(OLD, 'third_party/FEBio/cbuild_fric/bin/febio4'))",
        'same')],
    'work/agents/verifier/v07_stick_creep.py': [
        ('"""Verifier r0003, test V07 (= V02 re-run on the current code, paths after the repo split, Ft ratio as argument): does',
         '"""Block deck of the stick-creep test (used by V12 and V17e-h; Ft ratio as argument): does', 'neutral title'),
        ("import os, sys, site, json, subprocess\n", "import os, sys, json, subprocess\n", 'no user-site library preload (machine-specific)'),
        ("sys.path.insert(0, site.getusersitepackages())          # python -I drops the user site (torch, cupy and their numpy live there)\n"
         "os.environ.setdefault('CUDA_PATH', os.path.join(site.getusersitepackages(), 'nvidia/cuda_runtime'))   # CuPy kernel headers\n"
         "import ctypes                                            # NVIDIA pip-wheel libraries are not found under python -I: preload\n"
         "for _l in ('cuda_nvrtc/lib/libnvrtc.so.12', 'cu12/lib/libcudss.so.0'):\n"
         "    ctypes.CDLL(os.path.join(site.getusersitepackages(), 'nvidia', _l), mode=ctypes.RTLD_GLOBAL)\n"
         "site.ENABLE_USER_SITE = True\n", "", 'same'),
        ("P = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))", "P = os.path.dirname(os.path.dirname(HERE))", 'new location gpufe/verify/'),
        ("OUT = os.path.join(HERE, 'v07_stick_creep')", "OUT = os.path.join(P, 'results/gpufe_verify/block_deck_v07')", 'run output under results/'),
        ("usage: V07_RATIO=0.5 python work/agents/verifier/v07_stick_creep.py", "usage: V07_RATIO=0.5 python gpufe/verify/block_deck_v07.py", 'new location')],
    'docs/GPUFE_VERIFICATION_PLAN.md': [
        ("qa-auditor 獨立核對", "獨立核對", 'internal tool name removed'),
        ("一個未看過我結論的 agent，只讀程式與計畫", "審查者未看過結論，只讀程式與計畫", 'internal tool name removed')],
    'gpufe/verify/status.py': [(
        "for r in S['registered']:\n    if not os.path.exists(os.path.join(ROOT, r['audit'])): bad.append(f\"{r['name']}: audit file missing\")",
        "WH = S.get('withheld_records', [])                                   # public copy: records listed here are held back on purpose\n"
        "for r in S['registered']:\n    if r['audit'] in WH: print(f\"{r['name']}: record withheld in this copy\"); continue\n"
        "    if not os.path.exists(os.path.join(ROOT, r['audit'])): bad.append(f\"{r['name']}: audit file missing\")",
        'records of the V20 item are withheld; the check names them instead of failing'), (
        "    if v['status'] == 'PASSED' and not (v.get('audit')",
        "    if v['status'] == 'PASSED' and v.get('audit') not in S.get('withheld_records', []) and not (v.get('audit')",
        'same')],
}


GLOBAL_SUB = [("os.path.join(ROOT, 'work/agents/verifier/v07_stick_creep.py')", "os.path.join(ROOT, 'gpufe/verify/block_deck_v07.py')"),
              ('work/agents/verifier/v07_stick_creep.py', 'gpufe/verify/block_deck_v07.py'),
              ("the verifier's block deck", 'the block deck'), ('驗證者角色的方塊算例', '方塊算例')]


def scrub(text):
    """absolute server paths -> repository-relative ones (the JSON check below proves nothing else changes)."""
    text = text.replace(SERVER_ROOT + os.path.basename(ROOT) + '/', '').replace(SERVER_ROOT + 'biocage_simulation_test_oct2026/', 'study/')
    return text.replace(SERVER_ROOT, '../')


def strip_paths(o):
    if isinstance(o, dict): return {k if '/' not in k else '<path>': strip_paths(v) for k, v in o.items()}
    if isinstance(o, list): return [strip_paths(v) for v in o]
    if isinstance(o, str) and '/' in o: return '<path>'
    return o


changes, bad = [], []
for name in os.listdir(DEST) if os.path.isdir(DEST) else []:
    if name != '.git': p = os.path.join(DEST, name); shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
os.makedirs(DEST, exist_ok=True)
out_files = {}
for p in SRC:
    raw = show(p); txt = raw.decode('utf-8')
    for old, new, why in PATCH.get(p, []):
        n = txt.count(old)
        if n != 1: bad.append(f'{p}: patch rule applies {n} times ({why[:60]})'); continue
        txt = txt.replace(old, new); changes.append(dict(file=p, why=why))
    for old, new in GLOBAL_SUB:
        if old in txt: txt = txt.replace(old, new); changes.append(dict(file=p, why=f'path of the block deck / wording: {old[:40]}'))
    t2 = scrub(txt)
    if t2 != txt: changes.append(dict(file=p, why='absolute server paths rewritten as relative paths')); txt = t2
    if p == 'results/gpufe_verify/status.json':
        d = json.loads(txt); d['withheld_records'] = sorted(set(r['audit'] for r in d['registered'] if r['audit'] in withheld))
        for v in list(d['items'].values()) + list(d['sub_items'].values()):
            if 'caveat_public' in v: v['caveat'], v['caveat_zh'] = v.pop('caveat_public'), v.pop('caveat_public_zh')
        for v in d['items'].values():
            if v.get('audit') in d['withheld_records']: v['note'] = 'details withheld in this public copy (they rest on FEBio findings not yet released)'
        d['note'] = ('Status of the gpufe verification items (plan docs/GPUFE_VERIFICATION_PLAN.md); gpufe/verify/status.py prints '
                     'the count sentence and checks the records. withheld_records: held back in this public copy.')
        txt = json.dumps(d, indent=1, ensure_ascii=False) + '\n'; changes.append(dict(file=p, why='withheld_records added, note reworded'))
        STATUS = d
    if p.endswith('.json') and p != 'results/gpufe_verify/status.json':
        if strip_paths(json.loads(raw)) != strip_paths(json.loads(txt)): bad.append(f'{p}: content changed beyond path strings')
    out = RENAME.get(p, p)
    os.makedirs(os.path.dirname(os.path.join(DEST, out)) or DEST, exist_ok=True)
    with open(os.path.join(DEST, out), 'w', encoding='utf-8') as f: f.write(txt)
    if p.endswith('.sh'): os.chmod(os.path.join(DEST, out), 0o755)
    out_files[out] = p

# ---------------------------------------------------------------- generated records (from status.json, never typed)
sys.path.insert(0, os.path.join(DEST, 'gpufe/verify'))
cnt = subprocess.run([sys.executable, os.path.join(DEST, 'gpufe/verify/status.py')], capture_output=True, text=True)
EN, ZH, NOTP = cnt.stdout.split('\n')[:3]
WORD = dict(PASSED='PASSED', OPEN='OPEN', DEV='DEV', NOT_GPUFE='not a gpufe item', FAILED_PART='part', FAILED='FAILED')
plan = show('docs/GPUFE_VERIFICATION_PLAN.md').decode('utf-8')
title = {}
for line in plan.splitlines():
    c = [x.strip() for x in line.split('|')]
    if len(c) > 3 and re.fullmatch(r'V\d+[ab]?', c[1]) and c[1] not in title: title[c[1]] = c[2]
key = lambda k: (int(re.sub(r'\D', '', k)), k)
rows = []
for k in sorted(list(STATUS['items']) + list(STATUS['sub_items']), key=key):
    v = STATUS['items'].get(k) or STATUS['sub_items'][k]; a = v.get('audit') or ''
    rec = ('withheld in this copy' if a in STATUS['withheld_records'] else f'[{os.path.basename(a)}]({os.path.relpath(a, "results/gpufe_verify")})') if a else ''
    cav = v.get('caveat', '')
    rows.append(f"| {k} | {title.get(k, '')} | {rec} | {WORD[v['status']]}{(' - ' + cav) if cav else ''} |")
VER = ('# gpufe verification: status\n\nGenerated by publish/febio_all_on_gpu/export.py from `status.json` (source commit '
       f'{COMMIT}). The plan with every pass rule is [docs/GPUFE_VERIFICATION_PLAN.md](../../docs/GPUFE_VERIFICATION_PLAN.md) '
       '(Traditional Chinese, as are the pre-registrations and audits in v2/).\n\n'
       f'{EN}.\n\n{ZH}。\n\n{NOTP[0].upper() + NOTP[1:]}.\n\n'
       f"Restriction: {STATUS['restriction']}.\n\n"
       '| Item | Plan title | Conclusion audit | Status |\n|---|---|---|---|\n' + '\n'.join(rows) + '\n')
open(os.path.join(DEST, 'results/gpufe_verify/VERIFICATION.md'), 'w', encoding='utf-8').write(VER)
chk = subprocess.run([sys.executable, os.path.join(DEST, 'gpufe/verify/status.py'), '--check'], capture_output=True, text=True)
if chk.returncode: bad.append('status.py --check in the export: ' + chk.stdout[-400:])

# ---------------------------------------------------------------- which checks run without the private study (generated)
import ast
LOCAL = {f[:-3] for d in ('gpufe', 'gpufe/verify') for f in os.listdir(os.path.join(DEST, d)) if f.endswith('.py')} | {'common', 'xplt'}
THIRD = {'numpy', 'torch', 'cupy', 'cupyx', 'nvmath', 'nvidia', 'scipy', 'matplotlib'}
STUDY_NAMES = {'AL', 'OLD', 'SNAP', 'LIG_LC'}
klass = {}
for d in ('gpufe', 'gpufe/verify'):
    for f in sorted(os.listdir(os.path.join(DEST, d))):
        if not re.match(r'(gate\d|v\d|v_)', f) or not f.endswith('.py'): continue
        src = open(os.path.join(DEST, d, f), encoding='utf-8').read(); tree = ast.parse(src); mods, names = set(), set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import): mods |= {a.name.split('.')[0] for a in n.names}
            elif isinstance(n, ast.ImportFrom) and n.module: mods.add(n.module.split('.')[0])
            elif isinstance(n, ast.Name): names.add(n.id)
        missing = sorted(m for m in mods if m not in LOCAL | THIRD and m not in sys.stdlib_module_names)
        study = sorted(names & STUDY_NAMES) + (['snapshot/'] if 'snapshot/' in src else [])
        if f == 'gate1_patch.py': study = []                          # its one study case is skipped when the model is absent
        klass[f'{d}/{f}'] = dict(missing_modules=missing, study_refs=study, febio=bool(re.search(r'\bFEBIO\b|febio4|PB\b|block_deck_v07', src)))
FC = json.load(open(os.path.join(HERE, 'static/results/gpufe_verify/fresh_clone_programs.json')))['runs']
RAN = [r['command'].split()[0] for r in FC if r['exit'] == 0 and r['command'].startswith('gpufe/')]
OTHER = [k for k in klass if k not in RAN]
NEED = [k for k in OTHER if klass[k]['missing_modules'] or klass[k]['study_refs']]
CHECKS = ('- **Run to completion from a fresh clone of this repository** (they write their own small models; list generated from '
          '[results/gpufe_verify/fresh_clone_programs.json](results/gpufe_verify/fresh_clone_programs.json)): ' +
          ', '.join(f"`{k}`" + (' (FEBio)' if klass.get(k, {}).get('febio') else '') for k in RAN) +
          '. (FEBio) = also runs FEBio 4 for comparison. `v16_anchor_rule.py` also needs a FEBio build with the stick-memory patch of '
          'GPU-FEBio-Converger (`FEBIO_STICKMEM_BIN`).\n- **The other programs** in `gpufe/verify/` were not run from a clone. Many take the '
          'path of a model as an argument (the study models are private); ' + str(len(NEED)) + ' of them also import modules that are not in this repository or '
          'refer to the private study folder (`GPUFE_STUDY_ROOT`): ' + ', '.join(f"`{os.path.basename(k)}`" for k in NEED) +
          '. [gpufe/verify/CHECK_DEPENDENCIES.json](gpufe/verify/CHECK_DEPENDENCIES.json) lists, per program, the modules it imports '
          'that are missing here and its references to the study folder. They are published so that the method of each check can be read.')
json.dump(klass, open(os.path.join(DEST, 'gpufe/verify/CHECK_DEPENDENCIES.json'), 'w'), indent=1)

# ---------------------------------------------------------------- static files (README etc.), status block filled in
RP = json.load(open(os.path.join(HERE, 'static/results/gpufe_verify/fresh_clone_reproduction.json')))['gates']
REPRO = (f"{sum(bool(g['passed_rerun']) for g in RP.values())} of {len(RP)} gate checks passed when rerun from a fresh clone of this "
         f"repository; the largest difference from the shipped reports was {max(g['max_diff_over_largest_value_of_same_name'] for g in RP.values()):.0e} "
         "of the largest value of the same quantity (relative to the value itself, up to "
         f"{max(g['max_rel_diff'] for g in RP.values()):.1f}, on values near zero)")
for dp, _, fs in os.walk(os.path.join(HERE, 'static')):
    for fn in fs:
        s = os.path.join(dp, fn); rel = os.path.relpath(s, os.path.join(HERE, 'static'))
        os.makedirs(os.path.dirname(os.path.join(DEST, rel)) or DEST, exist_ok=True)
        txt = open(s, encoding='utf-8').read().replace('{{COUNT_EN}}', EN).replace('{{COUNT_ZH}}', ZH).replace('{{COMMIT}}', COMMIT).replace('{{REPRO}}', REPRO).replace('{{CHECKS}}', CHECKS).replace('{{NOT_PASSED}}', NOTP[0].upper() + NOTP[1:])
        txt = txt.replace('{{RESTRICTION}}', STATUS['restriction'])
        open(os.path.join(DEST, rel), 'w', encoding='utf-8').write(txt)
        if fn.endswith('.sh'): os.chmod(os.path.join(DEST, rel), 0o755)

# ---------------------------------------------------------------- trace scan of everything written
PAT = re.compile('|'.join([r'/raid/', 'jupyter-al[z]', 'cl[a]ude', 'anthr[o]pic', 'co-auth[o]red', 't[o]nsil', r'/tmp/', r'[\w.+-]+@[\w-]+\.[\w.]+',
                            r'tens4ds', r're-?tie', '重黏', r'0\.33 times']), re.I)      # last four: FEBio findings not yet released
ALLOW = re.compile(r'git@github\.com|git@hf\.co')
hits = []
for dp, dn, fs in os.walk(DEST):
    if '.git' in dp.split(os.sep): continue
    for fn in fs:
        p = os.path.join(dp, fn)
        for i, line in enumerate(open(p, encoding='utf-8', errors='replace'), 1):
            for m in PAT.finditer(line):
                if not ALLOW.search(line[max(0, m.start() - 4):m.end() + 12]): hits.append(f'{os.path.relpath(p, DEST)}:{i}: {m.group(0)}')
bad += ['trace: ' + h for h in hits]

man = dict(source_commit=COMMIT, files={o: dict(source=s, sha256=hashlib.sha256(open(os.path.join(DEST, o), 'rb').read()).hexdigest())
                                         for o, s in sorted(out_files.items())},
           changes_on_export=changes, withheld=withheld, problems=bad)
json.dump(man, open(os.path.join(DEST, 'EXPORT_MANIFEST.json'), 'w'), indent=1, ensure_ascii=False)
print(f'exported {len(out_files)} files from {COMMIT}; {len(changes)} changes; {len(withheld)} withheld; {len(bad)} problems')
for b in bad: print('PROBLEM', b)
sys.exit(1 if bad else 0)
