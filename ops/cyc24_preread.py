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
2026-12-30, register item D-20261228-39 of the layer-B audit 2026-12-28b (before any use; no acknowledgement file exists). (a) A note in
the acknowledgement file clears only a LOOK line that it quotes word for word; a line that comes up later is not cleared by an older note.
(b) The line "mechanism could not be evaluated" cannot be acknowledged. (c) The 40 characters are counted beside the quoted lines. Also: the
stderr log, the FEBio log and the file the leg started from are listed for every started leg that is not a gated leg, with or without an end
record (the rule text of pending item 109).
Layer-B audit 2026-12-28a (same day), two more parts. (1) A leg that was started and is not the gated leg of its segment (cut from
outside, time cap, error end, gate not met) is read by the read program too (amendment 2: launch record, stderr log, FEBio log, the file
it started from, its three logs), and its peaks can stand against a pass. With those files absent the read takes the leg as "counts for
nothing" or "computed nothing": a peak over the limit would no longer stand against a pass. Every started leg is listed now with these
files and its start mark (a leg counts as started when its start mark is there or the lane log holds its start line); an absent one counts. A leg that truly left no log shows here as ABSENT too: then a person has to look and to write down why
before the read; this program does not decide it. (2) PREREAD OK was printed while lanes were still running: "OK" said only that the
listed files are there. Now both lanes must have their done line (CYC24 LANE DONE) in the lane logs, or the answer is NOT OK.
Short re-read of that audit (item D-20261228-19), third part. A cut leg whose logs were emptied, or whose start file was changed, is a
leg the registration itself says does not count: neither the read nor a list of files can tell "never counted" from "emptied afterwards".
So for every started leg that is not a gated leg the check now calls the read program's own leg_mechanism (it reads the leg's records and
logs; its copy of the C3 log goes to a temporary folder outside the project) and looks whether the leg's logs hold anything. A leg the read
would NOT count because a mechanism check fails or a log is empty makes the answer NOT OK until a person has looked and has written the
reason into human_study/al_v2/gap_1208/cyc24_preread_ack_<design>_<leg>.txt (40 characters or more): then the leg is printed as LOOKED AT
with the first line of that file and those lines no longer count. An ABSENT file of a started leg can NOT be acknowledged (same day, before
any use: a written note must not clear the very case of item D-20261228-12, a deleted file that turns "over the limit" into a pass; it
stays NOT OK until the file is back or the read program itself gives at most 沒有答案 for it, pending item 109). The same holds for a
start mark that is gone (put it back from the lane log's start line) and for everything of run A or of a gated leg.
Call it on the day of the read, BEFORE `python3 ops/cyc24_read.py`; go on only when it prints PREREAD OK.
main(root) is for the property test (a stand-in tree; the registered program's own short list, which knows no root, is left out there).
usage: python3 ops/cyc24_preread.py        exit 0 = every input is there, exit 1 = something is absent (listed)
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cyc24_read as R


def need(p, root=None):
    cd, src, _ = R.paths(p, root)
    files = [cd, os.path.join(cd, 'relay_legs.json')] + [os.path.join(src, 'w_flexion', g) for g in R.LOGS] + list(R.stored_records(p))
    files += [os.path.join(src, g) for g in R.LOGS] + [os.path.join(src, 'launch.json'), os.path.join(cd, 'w_flexion', 'physio_schedule.json'), os.path.join(cd, 'w_S1', 'case.json')]
    files += [os.path.join(src, 'w_flexion', 'physio_schedule.json')]          # D-20261226-184: e10_cycles.main(<run A>/w_flexion) opens it first
    return cd, src, files


def legs(p, root=None):
    """per segment: (segment, used leg or None, files of the leg the read needs, lines of a gate that no longer equals the lane's record)"""
    cd, src, _ = R.paths(p, root); out = []
    for k in range(1, R.NSEG + 1):
        l = R.used_leg(cd, k)
        # an end record that is gone hides its leg from used_leg: the lane's own marks of an ended leg (gate record, done mark) ask for it
        lost = [os.path.join(cd, 'resources_%s.json' % q) for q in R.OUT.names(k) if q != l and not os.path.isfile(os.path.join(cd, 'resources_%s.json' % q))
                and (os.path.exists(os.path.join(cd, 'gate_%s.json' % q)) or os.path.exists(os.path.join(cd, 'done_%s' % q)))]
        if not l: out.append((k, None, lost, [])); continue
        w = os.path.join(cd, 'w_' + l)
        files = [os.path.join(cd, 'resources_%s.json' % l), os.path.join(cd, 'launch_%s.json' % l), os.path.join(cd, 'gate_%s.json' % l),
                 os.path.join(w, 'leg_end.dmp')] + [os.path.join(w, g) for g in R.LOGS] + lost
        diff = []; st = R.jload(os.path.join(cd, 'gate_%s.json' % l))
        try: now = R.gate_leg(p, l, root, write=False)
        except Exception as e: now = None; diff.append('gate could not be evaluated: %s: %s' % (type(e).__name__, str(e)[:120]))
        if now is not None and st is not None:
            if bool(now.get('ok')) != bool(st.get('ok')): diff.append('gate ok now %s, lane record %s' % (now.get('ok'), st.get('ok')))
            a, b = now.get('checks') or {}, st.get('checks') or {}
            diff += ['check "%s": now %s, lane record %s' % (c, a.get(c), b.get(c)) for c in sorted(set(a) | set(b)) if a.get(c) != b.get(c)]
        out.append((k, l, files, diff))
    return out


def lane_log(p, root=None): return os.path.join(root or R.P, 'human_study/al_v2/gap_1208/lane_cyc24_%s.log' % p)


def lane_lines(p, root=None):
    f = lane_log(p, root)
    return [x for x in open(f, errors='ignore')] if os.path.isfile(f) else []


def started(p, root=None):
    """every started leg that is not the gated used leg of its segment: (leg, files the read program takes from it).
    Started = the start mark started_at_<leg> is there OR the lane log has the start line of the leg ("leg <leg> start on GPU"): the read
    program looks at the start mark alone, so a start mark that is gone would hide the leg from the read; here it counts as absent."""
    cd, src, _ = R.paths(p, root); rec = R.jload(os.path.join(cd, 'relay_legs.json')) or {}; out = []
    logged = set(re.findall(r'leg (S\d[b-z]?) start on GPU', ''.join(lane_lines(p, root))))
    for k in range(1, R.NSEG + 1):
        u = R.used_leg(cd, k); g = R.jload(os.path.join(cd, 'gate_%s.json' % u)) if u else None
        for l in R.OUT.names(k):
            mark = os.path.join(cd, 'started_at_' + l)
            if not (os.path.exists(mark) or l in logged): continue
            if l == u and g and g.get('ok'): out.append((l, [mark])); continue          # the gated leg: its files are in legs(); only its start mark here
            w = os.path.join(cd, 'w_' + l); L = (rec.get('legs') or {}).get(l) or {}
            files = [mark, os.path.join(cd, 'launch_%s.json' % l)] + [os.path.join(w, x) for x in R.LOGS]
            # 2026-12-30: for every such leg, with or without an end record (the rule text of pending item 109 lists these files for each of them)
            files += [os.path.join(cd, 'stderr_%s.log' % l), os.path.join(w, 'case.log'), os.path.normpath(os.path.join(w, L.get('archive') or 'no archive recorded'))]
            if os.path.exists(os.path.join(cd, 'OUTSIDE_%s.json' % l)):               # amendment 6: the record and its evidence copies
                files += [os.path.join(cd, e['copy']) for e in (R.jload(os.path.join(cd, 'OUTSIDE_%s.json' % l)) or {}).get('evidence', [])]
            out.append((l, files))
    return out


def lane_done(p, root=None): return any(('CYC24 LANE DONE %s' % p) in x for x in lane_lines(p, root))


def main(root=None):
    bad = 0; P = root or R.P
    for p in R.DESIGNS:
        if not lane_done(p, root): print(f"{p}: the lane has no done line (CYC24 LANE DONE {p}) in its log: the read is not allowed yet"); bad += 1
        cd, src, files = need(p, root); miss = [f for f in files if not os.path.exists(f)]
        listed = set(R.inputs_missing(p)) if root is None else set(); miss += [f for f in listed if f not in miss]
        cj = os.path.join(cd, 'w_S1', 'case.json'); rs = None
        if os.path.exists(cj): rs = (json.load(open(cj)).get('params') or {}).get('restart_source')
        ok_rs = bool(rs) and os.path.realpath(os.path.join(P, rs)) == os.path.realpath(src)
        print(f"{p}: {len(files)} inputs, absent {len(miss)}; w_S1 restart source is run A: {ok_rs}")
        for f in miss: print('   ABSENT', os.path.relpath(f, P))
        bad += len(miss) + (0 if ok_rs else 1)
        for k, l, lf, diff in legs(p, root):
            if not l:
                print(f"   segment {k}: no used leg (no end record of S{k} or S{k}b)" + ('; not counted here' if not lf else '; the lane marked an ended leg, its end record is absent'))
                for f in lf: print('      ABSENT', os.path.relpath(f, P))
                bad += len(lf); continue
            lm = [f for f in lf if not os.path.exists(f)]
            print(f"   segment {k}, leg {l}: {len(lf)} files, absent {len(lm)}; gate evaluated again equals the lane's record: {not diff and not lm}")
            for f in lm: print('      ABSENT', os.path.relpath(f, P))
            for d in diff: print('      GATE', d)
            bad += len(lm) + len(diff)
        for l, sf in started(p, root):
            sm = [f for f in sf if not os.path.exists(f)]
            if len(sf) == 1:                                    # a gated leg: only its start mark is asked for here
                for f in sm: print(f"   started leg {l}: start mark absent"); print('      ABSENT', os.path.relpath(f, P))
                bad += len(sm); continue
            mark = [f for f in sm if os.path.basename(f).startswith('started_at_')]; sm = [f for f in sm if f not in mark]
            look = ['empty: ' + os.path.relpath(f, P) for f in sf if os.path.basename(f) in R.LOGS + ('case.log',) and os.path.isfile(f) and os.path.getsize(f) == 0]
            try: look += ['mechanism check fails: ' + c for c, v in (R.leg_mechanism(p, l, root).get('checks') or {}).items() if not v] if not sm else []   # with a file absent the checks fail for that reason: the absent file is the line
            except Exception as e: look.append('mechanism could not be evaluated: %s: %s' % (type(e).__name__, str(e)[:120]))
            ack = os.path.join(P, 'human_study/al_v2/gap_1208/cyc24_preread_ack_%s_%s.txt' % (p, l)); note = open(ack, errors='ignore').read().strip() if os.path.isfile(ack) else ''
            # 2026-12-30 (register item D-20261228-39): a note clears only a line that it quotes word for word, and only with 40 characters of
            # reason beside the quoted lines; "the mechanism could not be evaluated" is never cleared (nobody knows what the read would do with the leg)
            hard = [x for x in look if x.startswith('mechanism could not be evaluated')]; rest = note
            for x in look: rest = rest.replace(x, '')
            seen = [x for x in look if x not in hard and x in note] if len(rest.strip()) >= 40 else []
            print(f"   started leg {l} that is not a gated leg: {len(sf)} files the read takes from it, absent {len(sm)}; the read would count it: {not look and not sm}"
                  + (f"; LOOKED AT ({os.path.relpath(ack, P)}): {note.splitlines()[0][:120]}" if seen else ''))
            for f in mark + sm: print('      ABSENT', os.path.relpath(f, P))
            for x in look: print('      ' + ('(looked at) ' if x in seen else 'LOOK (cannot be acknowledged) ' if x in hard else 'LOOK ') + x)
            bad += len(mark) + len(sm) + len(look) - len(seen)
    print('PREREAD OK' if not bad else f'PREREAD NOT OK ({bad})'); return 1 if bad else 0


if __name__ == '__main__': sys.exit(main())
