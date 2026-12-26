"""CYC24, check before the one read (layer-B audit 2026-12-26e, item D-20261226-161; not part of the registered read program).

ops/cyc24_read.py asks for its inputs before it writes its marker (inputs_missing, amendment 3). The audit found that the read needs more
files than that list holds: with one of them absent the marker is written, the one read is used up, and the result is 作廢 or 沒有答案
(run A's cage_nodes.txt absent: 作廢 without an error line; run A's C3pot.txt or launch.json absent: 沒有答案 with empty read_errors).
This program lists every file of both lists and reads nothing else: it opens no plot file, reads no peak, writes no file.
Call it on the day of the read, BEFORE `python3 ops/cyc24_read.py`; go on only when it prints PREREAD OK.
usage: python3 ops/cyc24_preread.py        exit 0 = every input is there, exit 1 = something is absent (listed)
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cyc24_read as R


def need(p):
    cd, src, _ = R.paths(p)
    files = [cd, os.path.join(cd, 'relay_legs.json')] + [os.path.join(src, 'w_flexion', g) for g in R.LOGS] + list(R.stored_records(p))
    files += [os.path.join(src, g) for g in R.LOGS] + [os.path.join(src, 'launch.json'), os.path.join(cd, 'w_flexion', 'physio_schedule.json'), os.path.join(cd, 'w_S1', 'case.json')]
    return cd, src, files


def main():
    bad = 0
    for p in R.DESIGNS:
        cd, src, files = need(p); miss = [f for f in files if not os.path.exists(f)]
        listed = set(R.inputs_missing(p)); miss += [f for f in listed if f not in miss]
        cj = os.path.join(cd, 'w_S1', 'case.json'); rs = None
        if os.path.exists(cj): rs = (json.load(open(cj)).get('params') or {}).get('restart_source')
        ok_rs = bool(rs) and os.path.realpath(os.path.join(R.P, rs)) == os.path.realpath(src)
        print(f"{p}: {len(files)} inputs, absent {len(miss)}; w_S1 restart source is run A: {ok_rs}")
        for f in miss: print('   ABSENT', os.path.relpath(f, R.P))
        bad += len(miss) + (0 if ok_rs else 1)
    print('PREREAD OK' if not bad else f'PREREAD NOT OK ({bad})'); return 1 if bad else 0


if __name__ == '__main__': sys.exit(main())
