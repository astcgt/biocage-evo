#!/bin/bash
# Pending item 98 option A, step 2: the official tables are rebuilt with the round-2 sets in the official chain programs. Kept in a program so
# that the step does not depend on a session and the official tables are never left changed and uncommitted.
#
# NOT READY FOR THE OFFICIAL RUN (2026-12-26 12:25, walk in a clone): the commit hook of this repository refuses the commit of gate 5 while the
# documents still quote the class counts of the 149-design tables (quality rule R5). The step that recounts the cells and writes the counts
# has to run between gate 4 and gate 5; until it is in this program, `run` in the official tree would end at gate 5 with the tables restored.
#   run     each gate stops with an alert file and leaves results/method as committed:
#             1 results/method and the chain programs equal the commit; the programs are those the forecast was made with (sha256 list
#               beside the forecast)
#             2 the kept forecast tree is there and its class list holds the expected number of designs
#             3 `bash ops/verdict_chain_full.sh 3 2` (two passes, cache watcher inside), exit 0
#             4 `python3 ops/chain_tree_diff.py <forecast tree> . --expect-forecast`: no file differs from the forecast (but time fields and
#               the absolute path of the tree), no file of the forecast is absent, no file is new that the forecast does not hold (but the
#               files named below, which the official tree gained for other reasons), the class lists are the same
#             5 commit of results/method in one command (gate 1 made sure that nothing else waited there)
#           When gate 3, 4 or 5 is not met the tracked tables are restored from the commit, new files are moved to the marker folder
#           (reversible), and run.alert is written. Nothing is pushed.
#   status  the markers.
# It never calls a read program of a registered study. Left for a session after RUN DONE: push, ops/div04_bias.py, the capability cells
# DIV-03 / DIV-07 / DIV-04 and the cells marked stale, usage limit R21, the friction-demand document, class counts in today's documents,
# the round-2 sets in the platform's design-field check, the full quality check.
# usage (from the platform root, behind a placeholder of 6 threads):
#   bash scripts/5_compute/run_after_hold.sh biocage_chain98_live 6 <log> "cd <this repository> && bash ops/chain98_live.sh run"
# Test hooks (environment): CHAIN98_PLAT (platform root), CHAIN98_MARK (marker folder), CHAIN98_FORECAST (forecast tree), CHAIN98_NOCOMMIT=1
# (gate 5 prints the commit command and does not run it), CHAIN98_PASSES (default 2), CHAIN98_RUN (a stand-in command for the full chain of
# gate 3, for a walk of the gates in a clone).
cd "$(dirname "$0")/.." || exit 1
EVO=$PWD; PLAT=${CHAIN98_PLAT:-/raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026}
G=$PLAT/human_study/al_v2/gap_1208; M=${CHAIN98_MARK:-$G/chain98_live}; FC=${CHAIN98_FORECAST:-$G/chain98_dry_1226/forecast_tree/biocage-evo}
PASSES=${CHAIN98_PASSES:-2}; NDES=185
mkdir -p "$M"
PROGS=(ops/fric_compare.py ops/e07_batch.py ops/replicate_agreement.py ops/fric_compression.py ops/collect_split.py ops/mu_req_field.py ops/shortcut_consistency.py
       ops/obs01_batch.py ops/slipout_sheet.py ops/verdict_chain.sh ops/verdict_chain_full.sh ops/chain_tree_diff.py methods common)
# files the official tree holds and the forecast does not, for reasons other than this run (registrations and build records written after the copy)
ALLOW=(results/method/e10/CYC24_PREREGISTRATION.md 'results/method/e10/cyc24/*' results/method/fric/ARVAR_PREREGISTRATION.md 'results/method/fric/arvar*')
MSG="Official tables after pending item 98 option A: the official chain reads the round-2 sets (ops/verdict_chain_full.sh, two passes). Made by ops/chain98_live.sh; equal to the forecast from a copied tree by ops/chain_tree_diff.py --expect-forecast (class lists the same; no file differs but in time fields and the path of the tree)"
stamp() { date '+%F %T'; }
say() { echo "$(stamp) $*" | tee -a "$M/run.log"; }
dirty() { git status --porcelain -- results/method "${PROGS[@]}"; }
alert() { echo "$(stamp) $*" > "$M/run.alert"; say "ALERT $*"; }
restore() {   # back to the committed tables; files the run made new go to the marker folder (reversible)
  git status --porcelain -- results/method | grep -v '^??' | sed 's/^...//' | while read -r f; do git checkout -q -- "$f"; done
  git status --porcelain -uall -- results/method | sed -n 's/^?? //p' | while read -r f; do mkdir -p "$M/unexpected_new/$(dirname "$f")"; mv "$f" "$M/unexpected_new/$f"; done
  say "restored: results/method equals the commit again ($(dirty | wc -l) lines of difference left)"
}
case "$1" in
run)
  [ -f "$M/run.done" ] && { say "run is already done"; exit 0; }
  [ -f "$M/run.alert" ] && { say "an alert of an earlier run stands ($M/run.alert): a session must read it first"; exit 3; }
  say "RUN START (forecast tree $FC; passes $PASSES)"
  d=$(dirty); [ -z "$d" ] || { alert "gate 1: results/method or a chain program differs from the commit: $(echo "$d" | head -3 | tr '\n' ' ')"; exit 3; }
  n=$(python3 -c "import json,re; d=json.load(open('$FC/results/method/split/comp_by_design_merged.json')); print(sum(1 for k in d if re.match(r'^p\d{3}$', k)))" 2>/dev/null)
  [ "$n" = "$NDES" ] && [ -f "$FC/../programs_sha256.txt" ] || { alert "gate 2: the forecast tree or its program list is absent, or it holds ${n:-no} designs, not $NDES ($FC)"; exit 3; }
  ( cd "$EVO" && sha256sum -c --quiet "$FC/../programs_sha256.txt" ) >> "$M/run.log" 2>&1 || { alert "gate 1: a chain program is not the one the forecast was made with ($FC/../programs_sha256.txt)"; exit 3; }
  say "gates 1 and 2 met"
  if [ -n "$CHAIN98_RUN" ]; then say "gate 3 runs the stand-in: $CHAIN98_RUN"; bash -c "$CHAIN98_RUN" >> "$M/run.log" 2>&1; rc=$?
  else bash ops/verdict_chain_full.sh 3 "$PASSES" >> "$M/run.log" 2>&1; rc=$?; fi
  [ "$rc" = 0 ] || { restore; alert "gate 3: the full chain ended with exit $rc (results/method/verdict_chain_full.log); tables restored"; exit 3; }
  say "gate 3 met"
  a=(); for g in "${ALLOW[@]}"; do a+=(--allow-only-in-b "$g"); done
  python3 ops/chain_tree_diff.py "$FC" . --json "$M/live_vs_forecast.json" --expect-forecast "${a[@]}" > "$M/live_vs_forecast.txt" 2>&1; rc=$?
  tail -1 "$M/live_vs_forecast.txt" | tee -a "$M/run.log"
  [ "$rc" = 0 ] || { mkdir -p "$M/not_the_forecast"; cp -a results/method/split/comp_by_design_merged.json results/method/split/verdict_lists_merged.json results/method/fric/compare.json "$M/not_the_forecast/" 2>/dev/null
                     restore; alert "gate 4: the tables of the run are not the forecast ($M/live_vs_forecast.txt); tables restored"; exit 3; }
  say "gate 4 met"
  if [ "${CHAIN98_NOCOMMIT:-0}" = 1 ]; then say "gate 5 skipped by CHAIN98_NOCOMMIT: git add -- results/method && git commit -m <message> -- results/method"
  else
    git add -- results/method >> "$M/run.log" 2>&1 && git commit -q -m "$MSG" -- results/method >> "$M/run.log" 2>&1; rc=$?
    [ "$rc" = 0 ] && [ -z "$(dirty)" ] || { git reset -q -- results/method 2>/dev/null; restore; alert "gate 5: the commit of results/method did not end clean (exit $rc; see $M/run.log); tables restored"; exit 3; }
    say "gate 5 met: $(git log --oneline -1 | cut -c1-60)"
  fi
  stamp > "$M/run.done"; say "RUN DONE"
  ;;
status)
  for f in run.done run.alert; do [ -f "$M/$f" ] && echo "$f: $(cat "$M/$f")" || echo "$f: absent"; done
  tail -5 "$M/run.log" 2>/dev/null
  ;;
*) sed -n '2,25p' "$0"; exit 2;;
esac
