"""Case ids (pNNN) of the round-2 designs (PI 2026-12-11, pending item 43 U2 「照建議」).

The verdict chain keys a design on the first 4 characters of its case dir and has no height field, so every (design, height)
of a round needs its own pNNN. This program is the only place that hands them out. It reads a proposal file written by
ops/propose_round.py (left unchanged: it is part of the round-2 pre-registration) and appends one row per run to the table
results/round2/case_ids.json. The platform's new-design runner (scripts/5_compute/h63_new_design_runner.py) only reads that table.

Rules
  - p000-p149 are the first-round designs (platform human_study/al_v2/points.json): never handed out.
  - p900-p999 are test ids (platform checks such as smoke_A = p901 / p902): never handed out; listed in the table as reserved.
  - the next id is one above the highest id in the table, and at least p150; an id that already names a folder anywhere under
    the platform's human_study/al_v2/*/ is skipped (no two runs ever share a pNNN).
  - a (batch, design, height) that already has an id keeps it (running the program twice hands out nothing new).

usage: python ops/alloc_case_ids.py <proposals.json> --batch NAME            dry run: prints what it would add
       python ops/alloc_case_ids.py <proposals.json> --batch NAME --write    appends to results/round2/case_ids.json
"""
import os, sys, json, glob, re, time, argparse

E = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026')
TABLE = os.path.join(E, 'results/round2/case_ids.json')
FIRST_FREE, TEST_LO, TEST_HI = 150, 900, 999


def load_table():
    if not os.path.exists(TABLE):
        return dict(note=__doc__.split('\n\n')[0], rules=dict(first_round='p000-p149', test_ids='p900-p999', first_free='p150'),
                    reserved_test_ids={'p901': 'smoke_A 0.8 mm (platform check 2026-12-11, not a design)',
                                       'p902': 'smoke_A 0.5 mm (platform check 2026-12-11, not a design)'},
                    rows=[])
    return json.load(open(TABLE))


def used_on_disk():
    """every pNNN that names a folder or params file under the platform's al_v2 sets (archived sets are symlinks: glob follows them)"""
    out = set()
    for f in glob.glob(os.path.join(P, 'human_study/al_v2/*/p[0-9][0-9][0-9]*')):
        m = re.match(r'^p(\d{3})', os.path.basename(f))
        if m: out.add(int(m.group(1)))
    return out


def allocate(proposals, batch, table, disk):
    rows = table['rows']; have = {(r['batch'], r['design'], float(r['height_mm'])): r['id'] for r in rows}
    taken = {int(r['id'][1:]) for r in rows} | disk
    nxt = max([FIRST_FREE] + [int(r['id'][1:]) + 1 for r in rows])
    new = []
    for p in proposals:
        for run in p['runs']:
            key = (batch, p['id'], float(run['height_mm']))
            if key in have: continue
            while nxt in taken or nxt < FIRST_FREE: nxt += 1
            if nxt >= TEST_LO: sys.exit(f'no free id below p{TEST_LO} (test range): stop')
            r = dict(id=f'p{nxt:03d}', batch=batch, design=p['id'], height_mm=float(run['height_mm']), role=run.get('role'),
                     source=p.get('source'), family=p.get('family'), genes=dict(E_hard=p.get('E_hard_MPa'), E_soft=p.get('E_soft_MPa'), theta=p.get('theta')),
                     allocated=time.strftime('%Y-%m-%dT%H:%M'))
            new.append(r); taken.add(nxt); have[key] = r['id']; nxt += 1
    return new


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('proposals'); ap.add_argument('--batch', required=True); ap.add_argument('--write', action='store_true')
    a = ap.parse_args()
    if not re.match(r'^[A-Za-z0-9_.-]+$', a.batch): sys.exit('--batch: letters, digits, _ . - only')
    props = json.load(open(a.proposals))['proposals']; table = load_table()
    new = allocate(props, a.batch, table, used_on_disk())
    for r in new: print(r['id'], r['batch'], r['design'], r['height_mm'], r['source'])
    print(f'{len(new)} new ids' + ('' if a.write else ' (dry run: nothing written; add --write)'))
    if a.write and new:
        for r in new: r['proposals'] = os.path.relpath(os.path.abspath(a.proposals), E)
        table['rows'] += new; tmp = TABLE + '.tmp'
        json.dump(table, open(tmp, 'w'), indent=1, ensure_ascii=False); os.replace(tmp, TABLE)
        print('->', os.path.relpath(TABLE, E))


if __name__ == '__main__':
    main()
