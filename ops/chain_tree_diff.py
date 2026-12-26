#!/usr/bin/env python3
"""Compare the result tables of two trees of this repository (a forecast made in a copied tree against the live tree, or live before against live after).

Why: a rerun of the verdict chain changes live tables. The rule since 2026-12-26 is "run the chain in a copied tree first, then run it live, then check
that the live tables are the forecast". This program is that check, and the list of what a rerun changes (which files, which designs, which classes).

What it compares: every file under results/method that git tracks in tree A or exists in tree B's list (--files), but *.log. JSON files are compared after
the fields that only say WHEN or HOW LONG are taken out, at any depth: a field named in STAMP_KEYS whose value is text (a clock time), and a field named
in DURATION_KEYS. A field named `time` that holds a NUMBER is a result (the simulation time of a read-out state) and is compared like any value.
For each file it says one of:
  equal            byte-equal
  time-only        equal after the time fields are taken out
  differs          and then: the designs (pNNN) whose records differ, split into designs of the first round (p000-p149) and later ones, and the top-level
                   keys that differ and hold no design record
  only-in-A / only-in-B
It also prints the class of every design that differs between the two merged class lists (results/method/split/comp_by_design_merged.json).

  tree-path-only   equal after the absolute path of the folder that holds each tree is replaced by the token <work>, in both files (a read-out names the
                   program file that made it and the run folder it read, a stored error text names the file of its traceback; the platform repository
                   stands beside this one). A tree whose files hold the token already (a kept copy of a forecast) compares the same way.
  commit-only      equal after the field provenance/git is taken out of both files (found in the first official rerun, 2026-12-26 15:04: a
                   read-out names the commit of the tree it was made in; a forecast from a copied tree names another commit or none, so 1420 new
                   read-outs differed in that field alone). The field is taken out ONLY when the same record names the read-out program by its
                   content (provenance/script_sha256); that field and every other provenance field are compared.
When tree B is a git tree its untracked files under results/method are compared too (a rerun leaves its new files untracked until the commit).

usage: python3 ops/chain_tree_diff.py <tree A> <tree B> [--json <out file>] [--expect-equal] [--expect-forecast [--allow-only-in-b <glob>]... [--allow-differs <glob>]...]
       --expect-equal: exit 1 unless every file is equal, time-only, tree-path-only or commit-only
       --expect-forecast: the check after a live run (A = forecast tree, B = live tree). Exit 1 unless: no file differs but those that match an
                          --allow-differs glob (files of another study that changed since the forecast, named beforehand; the caller checks that
                          the run did not write them), no file is only in A, every file only in B matches one of the --allow-only-in-b globs
                          (files the live tree gained for other reasons, named beforehand), and the two merged class lists hold the same designs
                          with the same verdict and class.
Not covered: files outside results/method; a difference inside a clock-time or duration field; the meaning of a difference (that is the reader's work)."""
import fnmatch, json, os, re, subprocess, sys

STAMP_KEYS = {'time', 'generated', 'generated_at', 'timestamp', 'date', 'written'}      # taken out only when the value is text or empty: a clock time
DURATION_KEYS = {'wall_s', 'elapsed_s', 'run_time'}                                  # how long a step took: always taken out
PID = re.compile(r'^p\d{3}$')
SUB = 'results/method'
COMP = 'results/method/split/comp_by_design_merged.json'


TOKEN = b'<work>'


def tracked(tree, untracked=False):
    q = subprocess.run(['git', 'ls-files', SUB], cwd=tree, capture_output=True, text=True)
    if q.returncode == 0 and q.stdout.strip():
        new = subprocess.run(['git', 'ls-files', '--others', '--exclude-standard', SUB], cwd=tree, capture_output=True, text=True).stdout if untracked else ''
        return set((q.stdout + new).split('\n')) - {''}
    out = set()                                                     # a copied tree has no .git: every file under results/method
    for d, _, fs in os.walk(os.path.join(tree, SUB)):
        for f in fs: out.add(os.path.relpath(os.path.join(d, f), tree))
    return out


def strip(o):
    if isinstance(o, dict): return {k: strip(v) for k, v in o.items() if not (k in DURATION_KEYS or (k in STAMP_KEYS and (v is None or isinstance(v, str))))}
    if isinstance(o, list): return [strip(v) for v in o]
    return o


def no_commit(j):
    """the record without provenance/git, when it names its read-out program by content; else the record as it is"""
    p = j.get('provenance') if isinstance(j, dict) else None
    if isinstance(p, dict) and 'git' in p and isinstance(p.get('script_sha256'), str) and p['script_sha256']: return {**j, 'provenance': {k: v for k, v in p.items() if k != 'git'}}
    return j


def design_of(x):
    if isinstance(x, dict):
        for k in ('design', 'id', 'case', 'pid'):
            v = x.get(k)
            if isinstance(v, str) and PID.match(v): return v
    return None


def walk(a, b, path, designs, others):
    """collect the designs whose records differ; a difference that belongs to no design goes to `others` with its path"""
    if a == b: return
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if a.get(k) == b.get(k): continue
            if PID.match(str(k)): designs.add(k)
            else: walk(a.get(k), b.get(k), path + [str(k)], designs, others)
        return
    if isinstance(a, list) and isinstance(b, list):
        da, db = {design_of(x): x for x in a}, {design_of(x): x for x in b}
        if None not in da and None not in db and len(da) == len(a) and len(db) == len(b):      # a list of one record per design
            for k in set(da) | set(db):
                if da.get(k) != db.get(k): designs.add(k)
            return
        ids = lambda l: {x for x in l if isinstance(x, str) and PID.match(x)}
        if all(isinstance(x, str) for x in a + b):                                                # a list of design names
            designs.update(ids(a) ^ ids(b))
            if set(a) - ids(a) != set(b) - ids(b) or not (ids(a) ^ ids(b)): others.add('/'.join(path))
            return
    d = design_of(a) or design_of(b)
    if d: designs.add(d)
    else: others.add('/'.join(path))


def roots(*trees):
    """the spellings of the absolute path of the folder that holds each tree, longest first"""
    return sorted({os.path.dirname(f(t)).encode() for t in trees for f in (os.path.abspath, os.path.realpath)} - {b'/', b''}, key=len, reverse=True)


def no_root(data, rs):
    for r in rs: data = data.replace(r, TOKEN)
    return data


def compare(A, B, files):
    rows = []; rs = roots(A, B)
    for f in sorted(files):
        pa, pb = os.path.join(A, f), os.path.join(B, f)
        if not os.path.exists(pa): rows.append(dict(file=f, state='only-in-B')); continue
        if not os.path.exists(pb): rows.append(dict(file=f, state='only-in-A')); continue
        ba, bb = open(pa, 'rb').read(), open(pb, 'rb').read()
        if ba == bb: rows.append(dict(file=f, state='equal')); continue
        ba, bb = no_root(ba, rs), no_root(bb, rs)
        if ba == bb: rows.append(dict(file=f, state='tree-path-only')); continue
        if f.endswith('.json'):
            try: ja, jb = strip(json.loads(ba)), strip(json.loads(bb))
            except ValueError: rows.append(dict(file=f, state='differs', note='not readable as JSON')); continue
            if ja == jb: rows.append(dict(file=f, state='time-only')); continue
            if no_commit(ja) == no_commit(jb): rows.append(dict(file=f, state='commit-only')); continue
            designs, others = set(), set(); walk(ja, jb, [], designs, others)
            rows.append(dict(file=f, state='differs', first_round=sorted(d for d in designs if d <= 'p149'), later=sorted(d for d in designs if d > 'p149'), other_paths=sorted(others)[:40]))
        elif f.endswith('.csv'):
            la, lb = ba.decode(errors='replace').splitlines(), bb.decode(errors='replace').splitlines()
            key = lambda l: l.split(',')[0]
            da, db = {key(l): l for l in la}, {key(l): l for l in lb}
            ch = sorted(k for k in set(da) | set(db) if da.get(k) != db.get(k))
            rows.append(dict(file=f, state='differs', first_round=[k for k in ch if PID.match(k) and k <= 'p149'], later=[k for k in ch if PID.match(k) and k > 'p149'], other_paths=[k for k in ch if not PID.match(k)][:40]))
        else: rows.append(dict(file=f, state='differs', note='not a table this program reads'))
    return rows


def classes(tree):
    p = os.path.join(tree, COMP)
    if not os.path.exists(p): return {}
    t = json.load(open(p)); t = t.get('designs', t)
    return {k: (v.get('verdict'), v.get('class')) for k, v in t.items() if PID.match(str(k)) and isinstance(v, dict)}


def expect_forecast(rows, ca, cb, allow, allow_differs=()):
    """reasons why tree B is not the forecast A (empty list = it is)"""
    bad = []
    d = [r['file'] for r in rows if r['state'] == 'differs' and not any(fnmatch.fnmatchcase(r['file'], g) for g in allow_differs)]
    if d: bad.append(f'{len(d)} files differ (first: {d[0]})')
    oa = [r['file'] for r in rows if r['state'] == 'only-in-A']
    if oa: bad.append(f'{len(oa)} files of the forecast are absent (first: {oa[0]})')
    ob = [r['file'] for r in rows if r['state'] == 'only-in-B' and not any(fnmatch.fnmatchcase(r['file'], g) for g in allow)]
    if ob: bad.append(f'{len(ob)} files are not in the forecast and not named beforehand (first: {ob[0]})')
    if not ca or ca != cb: bad.append(f'the class lists differ or are absent ({len(ca)} and {len(cb)} designs; {len([k for k in set(ca) | set(cb) if ca.get(k) != cb.get(k)])} differ)')
    return bad


def main():
    skip = {i + 1 for i, x in enumerate(sys.argv) if x in ('--json', '--allow-only-in-b', '--allow-differs')}
    a = [x for i, x in enumerate(sys.argv) if i >= 1 and i not in skip and not x.startswith('--')]
    if len(a) < 2: print(__doc__); sys.exit(2)
    A, B = a[0], a[1]
    out = sys.argv[sys.argv.index('--json') + 1] if '--json' in sys.argv else None
    files = {f for f in tracked(A) | tracked(B, untracked=True) if not f.endswith('.log')}
    rows = compare(A, B, files)
    ca, cb = classes(A), classes(B)
    moved = {k: dict(A=ca.get(k), B=cb.get(k)) for k in sorted(set(ca) | set(cb)) if ca.get(k) != cb.get(k)}
    count = lambda c: {v: sum(1 for x in c.values() if x[0] == v) for v in sorted({x[0] for x in c.values()})}
    n = {s: sum(1 for r in rows if r['state'] == s) for s in ('equal', 'time-only', 'tree-path-only', 'commit-only', 'differs', 'only-in-A', 'only-in-B')}
    res = dict(A=os.path.abspath(A), B=os.path.abspath(B), files=len(rows), states=n, designs_A=len(ca), designs_B=len(cb), verdict_counts_A=count(ca), verdict_counts_B=count(cb),
               class_moved=moved, rows=[r for r in rows if r['state'] not in ('equal',)])
    if out: json.dump(res, open(out, 'w'), indent=1, ensure_ascii=False)
    print(f'files {len(rows)}: {n}')
    print(f'designs A {len(ca)} {count(ca)} | B {len(cb)} {count(cb)}')
    print(f'class differs for {len(moved)} designs: first round {[k for k in moved if k <= "p149"]}; later {len([k for k in moved if k > "p149"])}')
    for r in rows:
        if r['state'] in ('equal', 'time-only', 'tree-path-only', 'commit-only'): continue
        print(f"  {r['state']:10s} {r['file']}" + (f" | first round {len(r['first_round'])} {r['first_round'][:12]} | later {len(r['later'])} | other {r['other_paths'][:6]}" if 'first_round' in r else f" | {r.get('note', '')}"))
    if '--expect-equal' in sys.argv:
        bad = [r['file'] for r in rows if r['state'] not in ('equal', 'time-only', 'tree-path-only', 'commit-only')]
        print('EXPECT-EQUAL ' + ('MET' if not bad else f'NOT MET: {len(bad)} files')); sys.exit(1 if bad else 0)
    if '--expect-forecast' in sys.argv:
        allow = [sys.argv[i + 1] for i, x in enumerate(sys.argv[:-1]) if x == '--allow-only-in-b']
        ad = [sys.argv[i + 1] for i, x in enumerate(sys.argv[:-1]) if x == '--allow-differs']
        named = [r['file'] for r in rows if r['state'] == 'differs' and any(fnmatch.fnmatchcase(r['file'], g) for g in ad)]
        if named: print(f'differs and named beforehand (--allow-differs): {named}')
        bad = expect_forecast(rows, ca, cb, allow, ad)
        print('EXPECT-FORECAST ' + ('MET' if not bad else 'NOT MET: ' + '; '.join(bad))); sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
