#!/bin/bash
# Carries the registered screen check (results/gpufe_verify/v2/GPUFE_SCREEN_PREREGISTRATION.md) and the six-direction check
# of the intact segment (GPUFE_V18M_PREREGISTRATION.md) to their ends without a session. Run it in tmux; it can be started
# again at any time: a stage with a marker is skipped and a run name with a marker or a report is never started again.
# Stages (markers in results/gpufe_verify/v2/logs/screen/):
#   A      tuning-side runs (fit_screen_lists.py tuning; names dev_fit4_*)                         -> A.done
#   gate   fit_gate.py; when the gate does not hold: GATE_FAILED, no test design is run            -> gate.done
#   B      both windows of every test design (names scr_*)                                         -> B.done
#   R2     one rerun of every test window that a machine stop ended (names scr_*_r2)                -> R2.done
#   read   fit_screen_read.py scr_                                                                 -> read.done
#   V18M   stand-in (dev_v18m_standin), then six registered runs through regrun.sh, v18m_read.py   -> V18M.done
# A stage that could not finish (no card under the rule within the wait, or a YIELD file) ends the program with
# INCOMPLETE in the log; nothing is marked, and the next start goes on from there.
# Before every stage: the registration must be committed and unchanged, and gpufe/ must equal HEAD (apart from the files
# of REGRUN_FOREIGN); the commit is written to the log. Cards: fit_pick_card.sh (lowest place among the account's work).
# usage: bash fit_screen_autopilot.sh          (touch <logs/screen>/YIELD: no new run is started)
set -u
HERE=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$HERE/../.." && pwd); V2=$ROOT/results/gpufe_verify/v2; S=$V2/logs/screen
PY=/opt/tljh/user/bin/python3; FOREIGN=${REGRUN_FOREIGN:-gpufe/verify/v17g_hold_restart.py}
REG=results/gpufe_verify/v2/GPUFE_SCREEN_PREREGISTRATION.md; REG18=results/gpufe_verify/v2/GPUFE_V18M_PREREGISTRATION.md
export FIT_CARDS=${FIT_CARDS:-3 5 4 1 6 0 2} FIT_THREADS=1 FIT_MIN_FREE_MIB=${FIT_MIN_FREE_MIB:-16000} FIT_EXTRACT=1 FIT_DROP_XPLT=1
mkdir -p "$S"; A=$S/autopilot.log; cd "$HERE" || exit 2
say() { echo "$(date '+%F %T') $*" >> "$A"; }
tree_ok() {   # $1 = registration file
  [ -f "$ROOT/$1" ] && [ -n "$(git -C "$ROOT" log --oneline -1 -- "$1")" ] && [ -z "$(git -C "$ROOT" status --short -- "$1")" ] || { say "REFUSED: registration $1 is not committed or was changed"; return 1; }
  local d; d=$(git -C "$ROOT" status --short gpufe | awk '{print $2}' | grep -vxF "$FOREIGN")
  [ -z "$d" ] || { say "REFUSED: gpufe/ differs from HEAD: $d"; return 1; }
  say "tree ok at $(git -C "$ROOT" rev-parse --short HEAD) for $1"
}
lane() {      # $1 = stage name, $2 = list mode; returns 0 when every name of the list has a marker or a report
  local list=$S/$2.txt n miss=0
  $PY fit_screen_lists.py "$2" "$list" >> "$A" 2>&1 || { say "list $2 could not be written"; return 1; }
  bash fit_lane.sh "$S" "$list"
  while read -r n _; do case "$n" in ''|\#*) continue;; esac; [ -e "$S/$n.done" ] || [ -e "$V2/v20_window_$n.json" ] || miss=$((miss + 1)); done < "$list"
  [ $miss -eq 0 ] || { say "INCOMPLETE: stage $1 has $miss runs not started (no card under the rule, or YIELD)"; return 1; }
}
say "autopilot start (cards $FIT_CARDS)"
preflight v20_window.py fit_read.py fit_gate.py fit_screen_read.py > "$S/preflight.txt" 2>&1; grep -q "不通過 0 支" "$S/preflight.txt" || { say "REFUSED: preflight did not pass, see $S/preflight.txt"; exit 3; }
if [ ! -e "$S/A.done" ]; then tree_ok "$REG" || exit 3; lane A tuning || exit 5; touch "$S/A.done"; say "stage A done"; fi
if [ ! -e "$S/gate.done" ]; then
  [ -e "$S/GATE_FAILED" ] && { say "gate failed before: nothing more is run for the screen"; }
  if [ ! -e "$S/GATE_FAILED" ]; then
    $PY fit_gate.py > "$S/gate.txt" 2>&1; rc=$?
    if [ $rc -eq 0 ]; then touch "$S/gate.done"; say "gate holds"; else touch "$S/GATE_FAILED"; say "GATE DOES NOT HOLD (exit $rc): no test design is run; see $S/gate.txt"; fi
  fi
fi
if [ -e "$S/gate.done" ]; then
  if [ ! -e "$S/B.done" ]; then tree_ok "$REG" || exit 3; lane B test || exit 5; touch "$S/B.done"; say "stage B done"; fi
  if [ ! -e "$S/R2.done" ]; then tree_ok "$REG" || exit 3; lane R2 r2 || exit 5; touch "$S/R2.done"; say "stage R2 done"; fi
  if [ ! -e "$S/read.done" ]; then $PY fit_screen_read.py scr_ > "$S/read.txt" 2>&1 && touch "$S/read.done"; say "read: $(grep '^verdict' "$S/read.txt" | head -n 1)"; fi
fi
if [ ! -e "$S/V18M.done" ] && [ -f "$ROOT/$REG18" ]; then
  tree_ok "$REG18" || exit 3; export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
  if [ ! -e "$V2/v18m_standin_flex_pos_y.json" ]; then
    CARD=$(bash fit_pick_card.sh "$S") || { say "INCOMPLETE: no card for the V18M stand-in"; exit 5; }
    CUDA_VISIBLE_DEVICES=$CARD timeout -k 30 1800 $PY v18m_six.py flex_pos_y standin increments=4 > "$S/v18m_standin.log" 2>&1
    grep -q '"verdict": "\(pass\|fail\)"' "$S/v18m_standin.log" || { say "V18M stand-in did not run to a read-out: the six registered runs are not started; see $S/v18m_standin.log"; exit 6; }
    say "V18M stand-in ran to a read-out (its numbers are not used)"
  fi
  for d in flex_pos_y flex_neg_y lb_pos_x lb_neg_x ar_pos_z ar_neg_z; do
    [ -e "$V2/logs/v18m_reg_$d.before.txt" ] && continue
    CARD=$(bash fit_pick_card.sh "$S") || { say "INCOMPLETE: no card for v18m_reg_$d"; exit 5; }
    CUDA_VISIBLE_DEVICES=$CARD REGRUN_MIN_FREE_MIB=$FIT_MIN_FREE_MIB timeout -k 30 2400 bash regrun.sh "$REG18" "v18m_reg_$d" v18m_six.py "$d" reg >> "$A" 2>&1
  done
  $PY v18m_read.py reg > "$S/v18m_read.txt" 2>&1; touch "$S/V18M.done"; say "V18M read: $(grep '^verdict' "$S/v18m_read.txt" | head -n 1)"
fi
say "autopilot end"; echo "ALLDONE $(date '+%F %T')" >> "$A"
