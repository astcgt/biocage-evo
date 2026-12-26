#!/usr/bin/env python3
"""Compare the result tables of two trees of this repository (a forecast made in a copied tree against the live tree, or live before against live after).

Why: a rerun of the verdict chain changes live tables. The rule since 2026-12-26 is "run the chain in a copied tree first, then run it live, then check
that the live tables are the forecast". This program is that check, and the list of what a rerun changes (which files, which designs, which classes).

What it compares: every file under results/method that git tracks in tree A or exists in tree B's list (--files), but *.log. JSON files are compared after
the fields that only say WHEN or HOW LONG are taken out (TIME_KEYS, at any depth). For each file it says one of:
  equal            byte-equal
  time-only        equal after the time fields are taken out
  differs          and then: the designs (pNNN) whose records differ, split into designs of the first round (p000-p149) and later ones, and the top-level
                   keys that differ and hold no design record
  only-in-A / only-in-B
It also prints the class of every design that differs between the two merged class lists (results/method/split/comp_by_design_merged.json).

usage: python3 ops/chain_tree_diff.py <tree A> <tree B> [--json <out file>] [--expect-equal]
       --expect-equal: exit 1 unless every file is equal or time-only (the check after a live run: A = forecast tree, B = live tree)
Not covered: files outside results/method; a difference inside a time field; the meaning of a difference (that is the reader's work)."""
import json, os, re, subprocess, sys

TIME_KEYS = {'time', 'generated', 'generated_at', 'wall_s', 'timestamp', 'elapsed_s', 'date', 'run_time', 'written'}
PID = re.compile(r'^p\d{3}$')
SUB = 'results/method'
COMP = 'results/method/split/comp_by_design_merged.json'


def tracked(tree):
    q = subprocess.run(['git', 'ls-files', SUB], cwd=tree, capture_output=True, text=True)
    if q.returncode == 0 and q.stdout.strip(): return set(q.stdout.split('\n')) - {''}
    out = set()                                                     # a copied tree has no .git: every file under results/method
    for d, _, fs in os.walk(os.path.join(tree, SUB)):
        for f in fs: out.add(os.path.relpath(os.path.join(d, f), tree))
    return out


def strip(o):
    if isinstance(o, dict): return {k: strip(v) for k, v in o.items() if k not in TIME_KEYS}
    if isinstance(o, list): return [strip(v) for v in o]
    return o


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


def compare(A, B, files):
    rows = []
    for f in sorted(files):
        pa, pb = os.path.join(A, f), os.path.join(B, f)
        if not os.path.exists(pa): rows.append(dict(file=f, state='only-in-B')); continue
        if not os.path.exists(pb): rows.append(dict(file=f, state='only-in-A')); continue
        ba, bb = open(pa, 'rb').read(), open(pb, 'rb').read()
        if ba == bb: rows.append(dict(file=f, state='equal')); continue
        if f.endswith('.json'):
            try: ja, jb = strip(json.loads(ba)), strip(json.loads(bb))
            except ValueError: rows.append(dict(file=f, state='differs', note='not readable as JSON')); continue
            if ja == jb: rows.append(dict(file=f, state='time-only')); continue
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


def main():
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    if len(a) < 2: print(__doc__); sys.exit(2)
    A, B = a[0], a[1]
    out = sys.argv[sys.argv.index('--json') + 1] if '--json' in sys.argv else None
    files = {f for f in tracked(A) | tracked(B) if not f.endswith('.log')}
    rows = compare(A, B, files)
    ca, cb = classes(A), classes(B)
    moved = {k: dict(A=ca.get(k), B=cb.get(k)) for k in sorted(set(ca) | set(cb)) if ca.get(k) != cb.get(k)}
    count = lambda c: {v: sum(1 for x in c.values() if x[0] == v) for v in sorted({x[0] for x in c.values()})}
    n = {s: sum(1 for r in rows if r['state'] == s) for s in ('equal', 'time-only', 'differs', 'only-in-A', 'only-in-B')}
    res = dict(A=os.path.abspath(A), B=os.path.abspath(B), files=len(rows), states=n, designs_A=len(ca), designs_B=len(cb), verdict_counts_A=count(ca), verdict_counts_B=count(cb),
               class_moved=moved, rows=[r for r in rows if r['state'] not in ('equal',)])
    if out: json.dump(res, open(out, 'w'), indent=1, ensure_ascii=False)
    print(f'files {len(rows)}: {n}')
    print(f'designs A {len(ca)} {count(ca)} | B {len(cb)} {count(cb)}')
    print(f'class differs for {len(moved)} designs: first round {[k for k in moved if k <= "p149"]}; later {len([k for k in moved if k > "p149"])}')
    for r in rows:
        if r['state'] in ('equal', 'time-only'): continue
        print(f"  {r['state']:10s} {r['file']}" + (f" | first round {len(r['first_round'])} {r['first_round'][:12]} | later {len(r['later'])} | other {r['other_paths'][:6]}" if 'first_round' in r else f" | {r.get('note', '')}"))
    if '--expect-equal' in sys.argv:
        bad = [r['file'] for r in rows if r['state'] not in ('equal', 'time-only')]
        print('EXPECT-EQUAL ' + ('MET' if not bad else f'NOT MET: {len(bad)} files')); sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
