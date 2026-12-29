#!/bin/bash
# ARVAR2 starter (pre-registration results/method/fric/ARVAR2_PREREGISTRATION.md; platform pending item 107, option A): carries the study from
# "registered" to "read once" without a person.
#   (0) waits until BOTH lanes of the 24-cycle study have printed their done line (CYC24 LANE DONE p094 / p110 in gap_1208/lane_cyc24_<p>.log).
#       The item's own text: not before the 24-cycle study has ended. A CYC24 lane whose tmux session is gone without its done line is NOT taken as
#       an end: the starter writes an alert and stops (a person decides);
#   (0b) amendment 1 (2026-12-30, layer-B audit item D-20261230-11): then waits for the file gap_1208/arvar2/release_item101. The option the PI
#       answered reads: after the 24-cycle study has ended AND pending item 101 has an answer. The main-line session writes that file (first
#       line = the PI's sentence with its date) after the answer is on record in DECISIONS.md. No program that runs by itself writes it (not this
#       starter, not the lane, not the restart script) and no role of the design-evolution line; an empty file does not count (amendment 2);
#   (1) checks what ARVAR left: the insertion of p110 and p036 with its end record, the two window cases with their preflight record, and that
#       neither of the two windows was started before (nothing is built here);
#   (2) waits, WITHOUT a placeholder and without a thread, until one card has no compute process (order 3 5 4 1 6; never GPU 0 or GPU 2), then starts
#       the lane ops/arvar2_lane.sh through scripts/5_compute/run_after_hold.sh (tmux biocage_arvar2, 6 threads, one placeholder in the shared
#       scheduler for the life of the lane). The lane holds the caps and the 16-GPU-hour budget;
#   (3) waits for the end of the lane session and wants ARVAR2 ALL DONE in the lane log;
#   (4) runs the ONE read ops/arvar2_read.py through the launcher (tmux biocage_arvar2_read, 2 threads). The read program refuses a second read.
# Markers in platform human_study/al_v2/gap_1208/arvar2/:  lane.done  read.done  all.done  |  alert (first line = the reason; nothing more is done
# until a person has read it and removed it). It never commits, never pushes and writes no conclusion: the conclusion audit (postflight) is a
# person's step. Safe to run again after a stop of the server: a finished step is not run again (the lane and the read keep their one-start rules).
# This starter runs in plain tmux WITHOUT a placeholder: it uses no thread while it waits. Everything that computes goes through
# scripts/5_compute/run_after_hold.sh: the lane (6 threads) and the read (2 threads).
# usage: tmux new-session -d -s biocage_arvar2_start 'bash <evo>/ops/arvar2_start.sh'      (this script computes nothing itself)
#        bash ops/arvar2_start.sh status
# log: gap_1208/arvar2/start.log     last line: ARVAR2 START DONE
# ARVAR_PLATFORM (a folder that holds the file THIS_IS_A_STAND_IN) is for the walk on stand-ins only (session names end in _standin).
E=$(dirname "$(readlink -f "$0")"); SC=1; SFX=""
if [ -n "$ARVAR_PLATFORM" ]; then [ -f "$ARVAR_PLATFORM/THIS_IS_A_STAND_IN" ] || { echo "ARVAR_PLATFORM is set and is not a stand-in folder: refused"; exit 2; }; SC=${ARVAR_STANDIN_DIV:-1}; SFX=_standin; fi
cd "${ARVAR_PLATFORM:-$E/../../biocage_simulation_test_oct2026}" || exit 1
A=human_study/al_v2; M=$A/gap_1208/arvar2; L=$A/pilot_arvar2_lane.log; S=biocage_arvar2$SFX; SR=biocage_arvar2_read$SFX; LOG=$M/start.log
OUT=$E/../results/method/fric/arvar2.json; READ="python3 $E/arvar2_read.py"
[ -n "$SFX" ] && { OUT=$ARVAR_PLATFORM/arvar2.json; READ="python3 $ARVAR_PLATFORM/standin_read.py"; }      # a walk on stand-ins never calls the one read
mkdir -p $M
stamp() { date '+%F %T'; }
if [ "${1:-}" = status ]; then
  for f in lane.done read.done all.done alert; do [ -f $M/$f ] && echo "$f: $(head -1 $M/$f)"; done
  tmux has-session -t "=$S" 2>/dev/null && echo "lane session $S is alive"; tail -3 $LOG 2>/dev/null; tail -3 $L 2>/dev/null; [ -f $M/gpu_seconds.tsv ] && tail -2 $M/gpu_seconds.tsv; exit 0
fi
[ $# -eq 0 ] || { echo "usage: arvar2_start.sh [status]"; exit 2; }
[ -f $M/all.done ] && { echo "ARVAR2 has ended ($M/all.done): refused"; exit 3; }
[ -f $M/alert ] && { echo "an alert is open ($M/alert): refused until a person has read and removed it"; exit 3; }
exec 9> $M/start.lock; flock -n 9 || { echo "another ARVAR2 starter is running: refused"; exit 3; }
alert() { echo "$(stamp) ALERT $*" >> $LOG; echo "$(stamp) $*" > $M/alert; exit 1; }
free() { local out; out=$(nvidia-smi -i $1 --query-compute-apps=pid --format=csv,noheader 2>/dev/null) || return 1; [ -z "$out" ]; }
pick() { local c; for c in 3 5 4 1 6; do free $c && { echo $c; return; }; done; }
ended() { grep -q "^RUN_AFTER_HOLD DONE" "$1" 2>/dev/null; }
cyc24_done() { grep -q "CYC24 LANE DONE $1" $A/gap_1208/lane_cyc24_$1.log 2>/dev/null; }

echo "$(stamp) ARVAR2 starter (pid $$)" >> $LOG
if ! grep -q "ARVAR2 ALL DONE" $L 2>/dev/null && ! tmux has-session -t "=$S" 2>/dev/null; then
  told=""
  until cyc24_done p094 && cyc24_done p110; do
    for p in p094 p110; do
      cyc24_done $p || tmux has-session -t "=biocage_cyc24_$p$SFX" 2>/dev/null || alert "the 24-cycle lane of $p has no done line and its session biocage_cyc24_$p$SFX is gone: not taken as an end; a person decides, then start this script again"
    done
    [ -z "$told" ] && echo "$(stamp) waiting for the done lines of both 24-cycle lanes, one look every $((300 / SC)) s" >> $LOG; told=1; sleep $((300 / SC))
  done
  echo "$(stamp) both 24-cycle lanes have their done line" >> $LOG
  [ -s $M/release_item101 ] || echo "$(stamp) waiting for the answer to pending item 101 (file $M/release_item101, written by the main-line session after the answer is on record), one look every $((300 / SC)) s" >> $LOG
  until [ -s $M/release_item101 ]; do sleep $((300 / SC)); done
  echo "$(stamp) pending item 101 has its answer on record: $(head -1 $M/release_item101 | cut -c1-160)" >> $LOG
  for pw in p110:flexion p036:LB_left; do
    p=${pw%%:*}; w=${pw##*:}
    ls $A/pilot_arvar/${p}_gpu*/resources.json > /dev/null 2>&1 || alert "the insertion of $p in the variant has no end record (set pilot_arvar): nothing started"
    [ -f $A/pilot_arvarr/$p/preflight.json ] || alert "the window case of $p is not there (set pilot_arvarr, no preflight record): nothing started"
    [ ! -f $L ] && [ -e $A/pilot_arvarr/$p/started_at_$w ] && alert "window $p $w was started before this study's lane ever ran: nothing started; a person decides"
  done
  echo "$(stamp) waiting for a card with no compute process (order 3 5 4 1 6), one look every $((300 / SC)) s" >> $LOG
  g=""; until g=$(pick) && [ -n "$g" ]; do sleep $((300 / SC)); done
  n=$M/lane_run_$(date +%Y%m%d_%H%M%S).log                                  # a new log per start: the launcher refuses a log that carries a done-marker
  echo "$(stamp) GPU $g has no compute process: lane start through the launcher (log $n)" >> $LOG
  bash scripts/5_compute/run_after_hold.sh $S 6 $n "bash $E/arvar2_lane.sh $g" >> $LOG 2>&1 || alert "the launcher refused the lane start (see $LOG)"
  sleep 5
fi
if ! grep -q "ARVAR2 ALL DONE" $L 2>/dev/null; then
  tmux has-session -t "=$S" 2>/dev/null && echo "$(stamp) lane session $S is alive: waiting for its end" >> $LOG
  while tmux has-session -t "=$S" 2>/dev/null; do sleep $((120 / SC)); done
  grep -q "ARVAR2 ALL DONE" $L 2>/dev/null || alert "the lane session ended without ARVAR2 ALL DONE in $L (a stop from outside?): look at the lane log, then start this script again"
fi
[ -f $M/lane.done ] || echo "$(stamp)" > $M/lane.done
echo "$(stamp) lane done" >> $LOG
if [ ! -f $M/read.done ]; then
  [ -f $M/read_run.log ] && ! ended $M/read_run.log && tmux has-session -t "=$SR" 2>/dev/null && { echo "$(stamp) the read session is alive: waiting" >> $LOG; while tmux has-session -t "=$SR" 2>/dev/null; do sleep 20; done; }
  if [ ! -f $M/read_run.log ]; then
    bash scripts/5_compute/run_after_hold.sh $SR 2 $M/read_run.log "$READ" >> $LOG 2>&1 || alert "the launcher refused the read (see $LOG)"
    sleep 5; while tmux has-session -t "=$SR" 2>/dev/null; do sleep 20; done
  fi
  ended $M/read_run.log || alert "the read session ended without a done-marker in $M/read_run.log: the read is NOT repeated; a person decides"
  grep -q "^RUN_AFTER_HOLD DONE rc 0 " $M/read_run.log && [ -f "$OUT" ] || alert "the read did not end with exit 0 and a study file ($M/read_run.log): the read is NOT repeated; a person decides"
  echo "$(stamp)" > $M/read.done; echo "$(stamp) read done: $(grep 'study verdict' $M/read_run.log | tail -1 | cut -c1-200)" >> $LOG
fi
echo "$(stamp)" > $M/all.done
echo "$(stamp) ARVAR2 START DONE" >> $LOG
