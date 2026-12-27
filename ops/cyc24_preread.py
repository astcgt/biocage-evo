"""CYC24, check before the one read (layer-B audit 2026-12-26e, item D-20261226-161; not part of the registered read program).

ops/cyc24_read.py asks for its inputs before it writes its marker (inputs_missing, amendment 3). The audit found that the read needs more
files than that list holds: with one of them absent the marker is written, the one read is used up, and the result is 作廢 or 沒有答案
(run A's cage_nodes.txt absent: 作廢 without an error line; run A's C3pot.txt or launch.json absent: 沒有答案 with empty read_errors).
This program lists every file of both lists: it opens no plot file, reads no peak, writes no file.
Short re-read of that audit, 2026-12-28 (item D-20261226-184): the first list of 2026-12-26 left out run A's own schedule file
(<run A>/w_flexion/physio_schedule.json, the first file methods/e10_cycles.py opens at the read gate; absent -> 作廢, the one read used up).
It is listed now. Added on the same day: for every segment with a used leg, the files the read takes from that leg (end record, launch
record, end checkpoint, the three logs) and the leg's mechanism gate evaluated again without writing (cyc24_read.gate_leg, write=False: it
reads the leg's records and its C3 rotation log, nothing of the cage) against the gate record the lane wrote (gate_<leg>.json). A file of
an ended leg that was moved or deleted to free disk space shows here, before the one read. A segment without a used leg is named, not
counted (the read program treats it by its own registered rules), unless the lane's gate record or done mark of a leg of that segment is
there: then the end record of that leg is gone and it counts as absent.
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
    files += [os.path.join(src, 'w_flexion', 'physio_schedule.json')]          # D-20261226-184: e10_cycles.main(<run A>/w_flexion) opens it first
    return cd, src, files


def legs(p):
    """per segment: (segment, used leg or None, files of the leg the read needs, lines of a gate that no longer equals the lane's record)"""
    cd, src, _ = R.paths(p); out = []
    for k in range(1, R.NSEG + 1):
        l = R.used_leg(cd, k)
        # an end record that is gone hides its leg from used_leg: the lane's own marks of an ended leg (gate record, done mark) ask for it
        lost = [os.path.join(cd, 'resources_%s.json' % q) for q in ('S%d' % k, 'S%db' % k) if q != l and not os.path.isfile(os.path.join(cd, 'resources_%s.json' % q))
                and (os.path.exists(os.path.join(cd, 'gate_%s.json' % q)) or os.path.exists(os.path.join(cd, 'done_%s' % q)))]
        if not l: out.append((k, None, lost, [])); continue
        w = os.path.join(cd, 'w_' + l)
        files = [os.path.join(cd, 'resources_%s.json' % l), os.path.join(cd, 'launch_%s.json' % l), os.path.join(cd, 'gate_%s.json' % l),
                 os.path.join(w, 'leg_end.dmp')] + [os.path.join(w, g) for g in R.LOGS] + lost
        diff = []; st = R.jload(os.path.join(cd, 'gate_%s.json' % l))
        try: now = R.gate_leg(p, l, write=False)
        except Exception as e: now = None; diff.append('gate could not be evaluated: %s: %s' % (type(e).__name__, str(e)[:120]))
        if now is not None and st is not None:
            if bool(now.get('ok')) != bool(st.get('ok')): diff.append('gate ok now %s, lane record %s' % (now.get('ok'), st.get('ok')))
            a, b = now.get('checks') or {}, st.get('checks') or {}
            diff += ['check "%s": now %s, lane record %s' % (c, a.get(c), b.get(c)) for c in sorted(set(a) | set(b)) if a.get(c) != b.get(c)]
        out.append((k, l, files, diff))
    return out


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
        for k, l, lf, diff in legs(p):
            if not l:
                print(f"   segment {k}: no used leg (no end record of S{k} or S{k}b)" + ('; not counted here' if not lf else '; the lane marked an ended leg, its end record is absent'))
                for f in lf: print('      ABSENT', os.path.relpath(f, R.P))
                bad += len(lf); continue
            lm = [f for f in lf if not os.path.exists(f)]
            print(f"   segment {k}, leg {l}: {len(lf)} files, absent {len(lm)}; gate evaluated again equals the lane's record: {not diff and not lm}")
            for f in lm: print('      ABSENT', os.path.relpath(f, R.P))
            for d in diff: print('      GATE', d)
            bad += len(lm) + len(diff)
    print('PREREAD OK' if not bad else f'PREREAD NOT OK ({bad})'); return 1 if bad else 0


if __name__ == '__main__': sys.exit(main())
