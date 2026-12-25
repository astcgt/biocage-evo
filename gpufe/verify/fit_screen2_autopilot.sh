#!/bin/bash
# Carries the second registered screen check (results/gpufe_verify/v2/GPUFE_SCREEN2_PREREGISTRATION.md) to its end
# without a session. Run it in tmux; it can be started again at any time: a stage with a marker is skipped and a run
# name with a marker or a report is never started again.
#   bash fit_screen2_autopilot.sh            the registered check: test designs, names scr2_*, markers in logs/screen2/
#   bash fit_screen2_autopilot.sh standin    the same path on tuning designs (STANDIN_ONLY, default p026; names
#                                            dev_scr2<STANDIN_TAG>_*, markers in logs/screen2_standin<_STANDIN_TAG>/);
#                                            needs no registration; its numbers are no result
# Stages:
#   check  fit_screen2_lists.py check (decks, FEBio folders, deck equality before the window step, line format) and the
#          guards of fit_screen2_rule.py against fit_screen2_guard.json
#   B      the one or two windows of every design, two lanes side by side (fit_screen2_lists.py order); after every
#          design the states of the lane are read WITHOUT values (fit_screen2_read.py states): three windows in a row
#          without an answer for a cause other than the machine write HOLD, and no new run starts          -> B.done
#   R2     one rerun of every window that a machine stop ended (names *_r2)                                -> R2.done
#   read   fit_screen2_read.py                                                                             -> read.done
# Before every stage: preflight of the programs must show no failure, the registration must be committed and unchanged
# (not in the stand-in mode), and gpufe/ must equal HEAD (apart from the files of REGRUN_FOREIGN).
# Frozen paths (gate 3 of the registration): the commit of the first start is stored in START_COMMIT. Before every design
# of a lane, and before the stages R2 and read, the solver (gpufe/ outside verify/), the runner v20_window.py, the two rule
# files and the three files of the verdict chain that the read-out uses must equal that commit; a difference writes
# FROZEN_CHANGED and nothing more is started (the registration is then void).
# HOLD: after the recorded note of the cause, the names of the windows that were looked at go into HOLD_ACK.txt (one per
# line) and HOLD is removed; the next start then goes on.
# A stage that could not finish (no card under the rule within the wait, YIELD, HOLD) ends the program with INCOMPLETE
# in the log; nothing is marked, and the next start goes on from there. With HOLD present nothing is started at all.
# An exit code of a program that is not one of its registered codes is never read as a verdict: the program stops.
# The plot files of the runs are kept (the read-out needs them; a corrected read program can read a run again).
# Cards: fit_pick_card.sh (lowest place among the account's work).   touch <markers>/YIELD: no new run is started.
set -u
HERE=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$HERE/../.." && pwd); V2=$ROOT/results/gpufe_verify/v2
PY=/opt/tljh/user/bin/python3; FOREIGN=${REGRUN_FOREIGN:-gpufe/verify/v17g_hold_restart.py}; MODE=${1:-reg}
REG=results/gpufe_verify/v2/GPUFE_SCREEN2_PREREGISTRATION.md
case "$MODE" in
  reg)     S=$V2/logs/screen2;         ARGS="prefix=scr2_ group=test";                   PRE=scr2_ ;;
  standin) T=${STANDIN_TAG:-}; S=$V2/logs/screen2_standin${T:+_$T}; PRE=dev_scr2${T}_; ARGS="prefix=$PRE group=tuning only=${STANDIN_ONLY:-p026}" ;;
  *) echo "usage: bash fit_screen2_autopilot.sh [standin]"; exit 2 ;;
esac
export FIT_CARDS=${FIT_CARDS:-6 3 5 4 1} FIT_THREADS=1 FIT_MIN_FREE_MIB=${FIT_MIN_FREE_MIB:-16000} FIT_EXTRACT=0 FIT_DROP_XPLT=0
mkdir -p "$S"; A=$S/autopilot.log; cd "$HERE" || exit 2
say() { echo "$(date '+%F %T') $*" >> "$A"; }
gate() {      # before every stage
  local pf="v20_window.py fit_read.py fit_screen2_guard.py fit_screen2_lists.py"
  [ "$MODE" = reg ] && pf="$pf fit_screen2_read.py"      # the read program names the registration: preflight refuses it while that file does not exist
  # shellcheck disable=SC2086
  preflight $pf > "$S/preflight.txt" 2>&1
  grep -q "不通過 0 支" "$S/preflight.txt" || { say "REFUSED: preflight did not pass, see $S/preflight.txt"; return 1; }
  if [ "$MODE" = reg ]; then
    [ -f "$ROOT/$REG" ] && [ -n "$(git -C "$ROOT" log --oneline -1 -- "$REG")" ] && [ -z "$(git -C "$ROOT" status --short -- "$REG")" ] || { say "REFUSED: registration $REG is not committed or was changed"; return 1; }
  fi
  local d; d=$(git -C "$ROOT" status --short gpufe | awk '{print $2}' | grep -vxF "$FOREIGN")
  [ -z "$d" ] || { say "REFUSED: gpufe/ differs from HEAD: $d"; return 1; }
  say "gate ok at $(git -C "$ROOT" rev-parse --short HEAD) (preflight: no failure)"
}
frozen() {    # gate 3: the frozen paths equal the commit of the first start
  local c rc i; c=$(cat "$S/START_COMMIT" 2>/dev/null) || { say "the start commit could not be read: nothing is started (no void)"; return 1; }
  for i in 1 2 3; do      # git diff --quiet: 0 = equal, 1 = a difference, any other code = git itself failed (tried again, never read as a difference)
    git -C "$ROOT" diff --quiet "$c" -- gpufe ':(exclude)gpufe/verify'; rc=$?
    [ $rc -eq 0 ] && { git -C "$ROOT" diff --quiet "$c" -- gpufe/verify/v20_window.py gpufe/verify/fit_screen_rule.py gpufe/verify/fit_screen2_rule.py methods/e03_mu_req.py methods/e04_dislocation.py common/xplt.py; rc=$?; }
    [ $rc -le 1 ] && break; sleep 20
  done
  [ $rc -eq 0 ] && return 0
  if [ $rc -eq 1 ]; then touch "$S/FROZEN_CHANGED"; say "FROZEN_CHANGED: a frozen path differs from the start commit $c (gate 3: the registration is void); nothing more is started"
  else say "the frozen paths could not be compared (git exit $rc, three tries): nothing more is started; this is NOT a difference and no void"; fi
  return 1
}
names() { $PY fit_screen2_lists.py order $ARGS | $PY -c "import sys, json; print(' '.join(json.load(sys.stdin)['$1']))"; }
half() {      # $1 = lane a or b: its designs one after the other
  local p list rc
  for p in $(names "lane_$1"); do
    if [ -e "$S/YIELD" ] || [ -e "$S/HOLD" ] || [ -e "$S/FROZEN_CHANGED" ]; then say "lane $1: YIELD, HOLD or FROZEN_CHANGED found, $p not started"; break; fi
    frozen || break
    list=$S/list_$p.txt
    $PY fit_screen2_lists.py design "$p" "$list" $ARGS >> "$A" 2>&1 || { say "lane $1: list of $p could not be written"; break; }
    bash fit_lane.sh "$S" "$list"
    $PY fit_screen2_read.py states "$1" "$S" $ARGS > "$S/states_$1.txt" 2>&1; rc=$?
    if [ $rc -eq 7 ]; then touch "$S/HOLD"; say "HOLD: lane $1, three windows in a row without an answer; no new run; see $S/states_$1.txt"; break; fi
    if [ $rc -ne 0 ]; then touch "$S/HOLD"; say "HOLD: the states program ended with exit $rc (no verdict, no state); see $S/states_$1.txt"; break; fi
  done
}
complete() {  # $1 = list file or "order": every run name has a marker or a report
  local n miss=0 f
  if [ "$1" = order ]; then f=$S/all_runs.txt; : > "$f"; for p in $(names order); do $PY fit_screen2_lists.py design "$p" "$S/list_$p.txt" $ARGS >> "$A" 2>&1; cat "$S/list_$p.txt" >> "$f"; done; else f=$1; fi
  while read -r n _; do case "$n" in ''|\#*) continue;; esac; [ -e "$S/$n.done" ] || [ -e "$V2/v20_window_$n.json" ] || miss=$((miss + 1)); done < "$f"
  [ $miss -eq 0 ]
}
say "autopilot start, mode $MODE (cards $FIT_CARDS)"
[ -e "$S/HOLD" ] && { say "HOLD present: nothing is started (it is removed only with a recorded note of the cause)"; exit 7; }
[ -e "$S/FROZEN_CHANGED" ] && { say "FROZEN_CHANGED present: nothing is started (gate 3)"; exit 8; }
if [ ! -e "$S/B.done" ]; then
  gate || exit 3
  fresh=1; ls "$S"/*.done > /dev/null 2>&1 && fresh=0
  $PY fit_screen2_lists.py check $ARGS fresh=$fresh > "$S/check.txt" 2>&1 || { say "REFUSED: the check before the runs does not hold, see $S/check.txt"; exit 4; }
  $PY -c "import json, fit_screen2_rule as R; g = json.load(open('$V2/fit_screen2_guard.json')); assert (g['G_U'], g['G_POST']) == (R.G_U, R.G_POST), (g['G_U'], g['G_POST'])" >> "$A" 2>&1 || { say "REFUSED: the guards of the rule file differ from fit_screen2_guard.json"; exit 4; }
  say "check holds: $(grep '^check:' "$S/check.txt" | head -n 1)"
  [ -e "$S/START_COMMIT" ] || { git -C "$ROOT" rev-parse HEAD > "$S/START_COMMIT"; say "start commit $(cat "$S/START_COMMIT")"; }
  half a & PA=$!; sleep 90; half b & PB=$!; wait $PA $PB
  complete order || { say "INCOMPLETE: stage B has runs not started (no card under the rule, YIELD or HOLD)"; exit 5; }
  [ -e "$S/HOLD" ] && { say "INCOMPLETE: HOLD"; exit 7; }
  [ -e "$S/FROZEN_CHANGED" ] && exit 8
  touch "$S/B.done"; say "stage B done"
fi
if [ ! -e "$S/R2.done" ]; then
  gate || exit 3; frozen || exit 8
  $PY fit_screen2_lists.py r2 "$S/r2.txt" $ARGS >> "$A" 2>&1 || { say "the rerun list could not be written"; exit 6; }
  bash fit_lane.sh "$S" "$S/r2.txt"
  complete "$S/r2.txt" || { say "INCOMPLETE: stage R2 has runs not started (no card under the rule, or YIELD)"; exit 5; }
  touch "$S/R2.done"; say "stage R2 done"
fi
if [ ! -e "$S/read.done" ]; then
  gate || exit 3; frozen || exit 8
  $PY fit_screen2_read.py "$PRE" ${ARGS#prefix=* } lane="$S" > "$S/read.txt" 2>&1; rc=$?
  [ $rc -eq 0 ] && grep -q '^verdict ' "$S/read.txt" || { say "the read program ended with exit $rc or without a verdict line: NOT a verdict; see $S/read.txt"; exit 6; }
  touch "$S/read.done"; say "read: $(grep '^verdict' "$S/read.txt" | head -n 1)"
fi
say "autopilot end"; echo "ALLDONE $(date '+%F %T')" >> "$A"
