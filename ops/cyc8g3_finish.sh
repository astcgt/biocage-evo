#!/bin/bash
# After the CYC8G3 read (p131, PI pending item 72 option A; read 2026-12-26, conclusion audit results/method/e10/CYC8G3_CONCLUSION_AUDIT.md):
# the one step that could not be done at once, kept in a program so that it does not depend on a session.
#
# Why it waits: the tail program of round-2 batch r1 (ops/r2_finish.py) compares the live result tables with its mirror before it scores
# (ops/r2_chain_mirror.py diff). A change of p131's class in the live tables before that score would stop it. So the live verdict chain is
# run only after that program has written its DONE line (or its final-score marker).
#
#   wait    sleep until the release, then `post`. A STOP or ALERT of the tail program is logged; it does not release.
#   post    refuses before the release. Then, each gate stops with an alert file and leaves the live tables as committed:
#             1 results/method and the chain programs equal the commit (nothing of another line is carried or overwritten)
#             2 the hold on the round-2 run sets is in force in ops/collect_split.py (the forecast below was made with it)
#             3 `bash ops/verdict_chain.sh 3` (behind a placeholder in the shared scheduler), exit 0
#             4 class change = p131 alone, [數值]/cycles-not-computable -> DESIGN/cyclic-displacement-limit-lowerbound; 149 designs;
#               lists fail 131, grey 10, open 5, pass 3; the tracked files that changed are exactly the ten of the run in a copied tree
#               (platform human_study/al_v2/gap_1208/chain_dry_1226/chain_dry_evidence.json, run 4); no new file under results/method
#             5 commit of the ten files by explicit paths in one command (a mirror build of the other line refuses a tree that differs
#               from its commit, so the tables are never left changed and uncommitted)
#           When gate 4 or 5 is not met the ten files are restored from the commit, new files are moved to the marker folder, and
#           post.alert is written. Nothing is pushed.
#   status  markers and the state of the release.
# Tried once on its whole main path in a clone before the first start (2026-12-26 04:47-04:52; platform human_study/al_v2/gap_1208/cyc8g3_finish_walk.log):
# refusal before the release; wait through a STOP and an ALERT, then the release, chain, gate 4, commit; a second call; gates 1, 2, 3, 4 and 5 each
# with its alert and the tables back at the commit; the chain behind a placeholder. The commit hook was tried on a view of this tree with the ten
# forecast tables: exit 0 with warnings (estimator report older than its input, capability cells to reconfirm).
# It never calls a read program. Left for a session after POST DONE: push, estimator refresh (h37 R23), capability cells (R27) and the
# registry texts that still say the p131 run is in progress, pending item 72, a dated line in the conclusion audit.
# usage: bash ops/cyc8g3_finish.sh wait|post|status      markers + logs: platform human_study/al_v2/gap_1208/cyc8g3_finish/
# Test hooks (environment): CYC8G3_PLAT (platform root), CYC8G3_R1DIR (finish folder of the tail program), CYC8G3_MARK (marker folder),
# CYC8G3_DIRECT=1 (run the chain in this shell, no placeholder), CYC8G3_TICK (seconds between looks, default 300).
cd "$(dirname "$0")/.." || exit 1
EVO=$PWD; PLAT=${CYC8G3_PLAT:-/raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026}
G=$PLAT/human_study/al_v2/gap_1208; M=${CYC8G3_MARK:-$G/cyc8g3_finish}; R1=${CYC8G3_R1DIR:-$EVO/work/round2/r1/finish}; TICK=${CYC8G3_TICK:-300}
mkdir -p "$M"
CLS=results/method/split/comp_by_design_merged.json; LISTS=results/method/split/verdict_lists_merged.json
FILES=(results/method/fric/compression_under_friction.json results/method/fric/shortcut_consistency.json results/method/mu_req_field.csv
       results/method/mu_req_field.json results/method/obs01/obs01_summary.json results/method/slipout/slipout_sheet.csv
       results/method/slipout/slipout_sheet.json results/method/split/comp_by_design_merged.json
       results/method/split/verdict_classes_merged.json results/method/split/verdict_lists_merged.json)
PROGS=(ops/fric_compression.py ops/collect_split.py ops/mu_req_field.py ops/shortcut_consistency.py ops/obs01_batch.py ops/slipout_sheet.py ops/verdict_chain.sh methods common)
MSG="Verdict chain after the CYC8G3 read (PI pending item 72 option A): p131 [數值]/cycles-not-computable -> DESIGN/cyclic-displacement-limit-lowerbound; no other design changes class (149 designs: fail 131, grey 10, open 5, pass 3). Made by ops/cyc8g3_finish.sh after the tail program of round-2 batch r1 had ended; the class change and the ten changed files equal the run in a copied tree of 2026-12-26"
stamp() { date '+%F %T'; }
say() { echo "$(stamp) $*" | tee -a "$M/finish.log"; }
released() { [ -f "$R1/score_final.done" ] || grep -q ' DONE ' "$R1/events.log" 2>/dev/null; }
classes() { python3 -c "import json; d=json.load(open('$CLS')); [print(p, d[p].get('class')) for p in sorted(d) if isinstance(d[p], dict)]"; }
dirty() { git status --porcelain -- results/method "${PROGS[@]}"; }
alert() { echo "$(stamp) $*" > "$M/post.alert"; say "ALERT $*"; }
restore() {   # back to the committed tables; files the run made new go to the marker folder (reversible)
  git checkout -q -- "${FILES[@]}"
  git status --porcelain -- results/method | sed -n 's/^?? //p' | while read -r f; do mkdir -p "$M/unexpected_new/$(dirname "$f")"; mv "$f" "$M/unexpected_new/$f"; done
  git status --porcelain -- results/method | grep -v '^??' | sed 's/^...//' | while read -r f; do git checkout -q -- "$f"; done
  rm -f "$M/chain.done"; say "restored: results/method equals the commit again ($(dirty | wc -l) lines of difference left)"
}
case "$1" in
wait)
  [ -f "$M/post.done" ] && { say "post is already done"; exit 0; }
  [ -f "$M/post.alert" ] && { say "an alert of an earlier run stands ($M/post.alert): a session must read it first"; exit 3; }
  say "WAIT START (release = final-score marker or DONE line of the tail program in $R1; look every $TICK s)"; last=""
  until released; do
    now="waiting"; [ -f "$R1/STOP" ] && now="waiting; the tail program has a STOP file"; grep -q ' ALERT ' "$R1/events.log" 2>/dev/null && now="$now; ALERT line in its events.log"
    [ "$now" != "$last" ] && { say "$now"; last=$now; }
    sleep "$TICK"
  done
  say "released: $(grep ' DONE ' "$R1/events.log" 2>/dev/null | tail -n 1 | cut -c1-160)"
  exec bash "$0" post ;;
post)
  [ -f "$M/post.done" ] && { say "post is already done ($(cat "$M/post.done"))"; exit 0; }
  [ -f "$M/post.alert" ] && { say "an alert of an earlier run stands ($M/post.alert): a session must read it first"; exit 3; }
  released || { say "refused: the tail program of batch r1 has not ended (no DONE line, no final-score marker)"; exit 1; }
  if [ ! -f "$M/chain.done" ]; then
    d=$(dirty); [ -n "$d" ] && { alert "gate 1: results/method or a chain program differs from the commit before the run; nothing was run: $(echo "$d" | head -n 5 | tr '\n' ';')"; exit 3; }
    python3 - <<'EOF' || { alert "gate 2: the hold on the round-2 run sets is not in force in ops/collect_split.py, or the read-out of p131 is not the one the forecast was made with; nothing was run"; exit 3; }
import json, re, sys
s = open('ops/collect_split.py').read()
m = re.search(r"^SETS = \(([^)]*)\)", s, re.M); sets = re.findall(r"'([^']+)'", m.group(1)) if m else None
ok = bool(sets) and not any(x.startswith(('r2_', 'pilot_mu03_r2')) for x in sets) and s.count("HELD_PREFIX = () if any(s.startswith(R2_PREFIX) for s in SETS) else R2_PREFIX") == 1 \
     and s.count("R2_PREFIX = ('r2_', 'pilot_mu03_r2')") == 1 and s.count('HELD_SETS(f)') == 2
v = json.load(open('results/method/e10/cyc8g3.json'))['designs']['p131'].get('verdict')
sys.exit(0 if ok and v == '超過位移限值（下界）' else 1)
EOF
    classes > "$M/classes_before.txt"; say "chain: start"
    if [ "${CYC8G3_DIRECT:-0}" = 1 ]; then bash ops/verdict_chain.sh 3; rc=$?
    else
      L=$M/chain_live_$(date +%m%d_%H%M%S).log   # a new name for each start: the launcher refuses a log that already carries a done-marker
      ( cd "$PLAT" && bash scripts/5_compute/run_after_hold.sh biocage_cyc8g3_chain 3 "$L" "cd '$EVO' && bash ops/verdict_chain.sh 3" ) >> "$M/finish.log" 2>&1 || { alert "the chain could not be started behind a placeholder (see $M/finish.log); nothing was run"; exit 3; }
      until grep -q 'RUN_AFTER_HOLD DONE' "$L" 2>/dev/null; do sleep 20; done
      rc=$(grep 'RUN_AFTER_HOLD DONE' "$L" | tail -n 1 | sed 's/.*DONE rc \([0-9]*\).*/\1/')
    fi
    [ "$rc" = 0 ] || { say "chain: exit $rc"; restore; alert "gate 3: the verdict chain ended with exit $rc (results/method/verdict_chain.log); tables restored"; exit 3; }
    stamp > "$M/chain.done"; say "chain: done"
  fi
  classes > "$M/classes_after.txt"; diff "$M/classes_before.txt" "$M/classes_after.txt" > "$M/class_diff.txt"
  git status --porcelain -- results/method > "$M/changed_files.txt"
  printf ' M %s\n' "${FILES[@]}" | sort > "$M/changed_expected.txt"
  why=$(python3 - "$M" <<'EOF'
import json, sys, os
M = sys.argv[1]; rd = lambda f: dict(l.rstrip('\n').split(' ', 1) for l in open(os.path.join(M, f)) if l.strip())
a, b = rd('classes_before.txt'), rd('classes_after.txt'); bad = []
ch = {p: (a.get(p), b.get(p)) for p in sorted(set(a) | set(b)) if a.get(p) != b.get(p)}
if ch != {'p131': ('[數值]/cycles-not-computable', 'DESIGN/cyclic-displacement-limit-lowerbound')}: bad.append(f'class changes {ch}')
if len(b) != 149: bad.append(f'{len(b)} designs, not 149')
L = json.load(open('results/method/split/verdict_lists_merged.json')); n = {k: len(L.get(k, [])) for k in ('fail', 'grey', 'open', 'both')}
if n != dict(fail=131, grey=10, open=5, both=3): bad.append(f'lists {n}')
got = sorted(l.rstrip('\n') for l in open(os.path.join(M, 'changed_files.txt')) if l.strip()); exp = sorted(l.rstrip('\n') for l in open(os.path.join(M, 'changed_expected.txt')) if l.strip())
if got != exp: bad.append(f'changed files: not expected {sorted(set(got) - set(exp))[:6]}, missing {sorted(set(exp) - set(got))[:6]}')
print('; '.join(bad))
EOF
  )
  if [ -n "$why" ]; then
    mkdir -p "$M/unexpected"; for f in "${FILES[@]}"; do cp -p "$f" "$M/unexpected/$(echo "$f" | tr '/' '_')" 2>/dev/null; done
    restore; alert "gate 4: the chain run is not the forecast one ($why); the tables it wrote are kept in $M/unexpected/, the live tables are restored"; exit 3
  fi
  say "gate 4 met: p131 alone changes class; 149 designs; fail 131, grey 10, open 5, pass 3; the ten forecast files changed"
  if git commit -q -m "$MSG" -- "${FILES[@]}" >> "$M/finish.log" 2>&1; then
    git rev-parse --short HEAD > "$M/commit.done"; say "committed $(cat "$M/commit.done")"
  else
    mkdir -p "$M/unexpected"; for f in "${FILES[@]}"; do cp -p "$f" "$M/unexpected/$(echo "$f" | tr '/' '_')" 2>/dev/null; done
    restore; alert "gate 5: the commit was refused (see $M/finish.log); the tables of the run are kept in $M/unexpected/, the live tables are restored"; exit 3
  fi
  left=$(dirty); [ -n "$left" ] && { alert "after the commit results/method or a chain program still differs from the commit: $(echo "$left" | head -n 5 | tr '\n' ';')"; exit 3; }
  stamp > "$M/post.done"
  say "POST DONE: next (a session) = push after the scans, estimator refresh (R23), capability cells one at a time (R27) and the registry texts on p131, pending item 72, a dated line in the CYC8G3 conclusion audit" ;;
status)
  released && echo "release: yes" || echo "release: no (tail program of batch r1 has not ended)"
  for n in chain commit post; do [ -f "$M/$n.done" ] && echo "$n done $(cat "$M/$n.done")" || echo "$n to do"; done
  [ -f "$M/post.alert" ] && echo "ALERT: $(cat "$M/post.alert")"; tail -n 3 "$M/finish.log" 2>/dev/null ;;
*) echo "usage: bash ops/cyc8g3_finish.sh wait|post|status"; exit 2 ;;
esac
