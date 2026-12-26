#!/bin/bash
# ARVAR starter (pre-registration results/method/fric/ARVAR_PREREGISTRATION.md): carries the study from "cases built" to "read once" without a person.
#   (1) checks that the three cases are built (ops/arvar_build.py; nothing is built here);
#   (2) waits, WITHOUT a placeholder and without a thread, until one card has no compute process (order 3 5 4 1 6; never GPU 0 or GPU 2), then starts
#       the lane ops/arvar_lane.sh through scripts/5_compute/run_after_hold.sh (tmux biocage_arvar, 6 threads, one placeholder hold_biocage_arvar
#       in the shared scheduler for the life of the lane). The lane holds the caps and the 24-GPU-hour budget;
#   (3) waits for the end of the lane session and wants ARVAR ALL DONE in the lane log;
#   (4) runs the ONE read ops/arvar_read.py through the launcher (tmux biocage_arvar_read, 2 threads). The read program refuses a second read.
# Markers in platform human_study/al_v2/gap_1208/arvar/:  lane.done  read.done  all.done  |  alert (first line = the reason; nothing more is done until
# a person has read it and removed it). It never commits, never pushes and writes no conclusion: the conclusion audit (postflight) is a person's step.
# Safe to run again after a stop of the server: a finished step is not run again (the lane and the read keep their own one-start rules).
# This starter runs in plain tmux WITHOUT a placeholder: it uses no thread while it waits (accepted 2026-12-26). Everything that computes goes through
# scripts/5_compute/run_after_hold.sh: the lane (6 threads) and the read (2 threads). The card this starter sees empty is only a first choice
# for the lane: the lane chooses its card itself, under the card lock human_study/al_v2/gap_1208/card_pick.lock.
# usage: tmux new-session -d -s biocage_arvar_start 'bash <evo>/ops/arvar_start.sh'      (this script computes nothing itself)
#        bash ops/arvar_start.sh status
# log: gap_1208/arvar/start.log     last line: ARVAR START DONE
# ARVAR_PLATFORM (a folder that holds the file THIS_IS_A_STAND_IN) is for the walk on stand-ins only (session names end in _standin).
E=$(dirname "$(readlink -f "$0")"); SC=1; SFX=""
if [ -n "$ARVAR_PLATFORM" ]; then [ -f "$ARVAR_PLATFORM/THIS_IS_A_STAND_IN" ] || { echo "ARVAR_PLATFORM is set and is not a stand-in folder: refused"; exit 2; }; SC=${ARVAR_STANDIN_DIV:-1}; SFX=_standin; fi
cd "${ARVAR_PLATFORM:-$E/../../biocage_simulation_test_oct2026}" || exit 1
A=human_study/al_v2; M=$A/gap_1208/arvar; L=$A/pilot_arvar_lane.log; S=biocage_arvar$SFX; SR=biocage_arvar_read$SFX; LOG=$M/start.log
OUT=$E/../results/method/fric/arvar.json; READ="python3 $E/arvar_read.py"
[ -n "$SFX" ] && { OUT=$ARVAR_PLATFORM/arvar.json; READ="python3 $ARVAR_PLATFORM/standin_read.py"; }      # a walk on stand-ins never calls the one read
mkdir -p $M
stamp() { date '+%F %T'; }
if [ "${1:-}" = status ]; then
  for f in lane.done read.done all.done alert; do [ -f $M/$f ] && echo "$f: $(head -1 $M/$f)"; done
  tmux has-session -t "=$S" 2>/dev/null && echo "lane session $S is alive"; tail -3 $L 2>/dev/null; [ -f $M/gpu_seconds.tsv ] && tail -2 $M/gpu_seconds.tsv; exit 0
fi
[ $# -eq 0 ] || { echo "usage: arvar_start.sh [status]"; exit 2; }
[ -f $M/all.done ] && { echo "ARVAR has ended ($M/all.done): refused"; exit 3; }
[ -f $M/alert ] && { echo "an alert is open ($M/alert): refused until a person has read and removed it"; exit 3; }
exec 9> $M/start.lock; flock -n 9 || { echo "another ARVAR starter is running: refused"; exit 3; }
alert() { echo "$(stamp) ALERT $*" >> $LOG; echo "$(stamp) $*" > $M/alert; exit 1; }
free() { local out; out=$(nvidia-smi -i $1 --query-compute-apps=pid --format=csv,noheader 2>/dev/null) || return 1; [ -z "$out" ]; }
pick() { local c; for c in 3 5 4 1 6; do free $c && { echo $c; return; }; done; }
ended() { grep -q "^RUN_AFTER_HOLD DONE" "$1" 2>/dev/null; }

echo "$(stamp) ARVAR starter (pid $$)" >> $LOG
for p in p094 p110 p036; do
  [ -d $A/pilot_arvar/$p ] || ls -d $A/pilot_arvar/${p}_gpu* > /dev/null 2>&1 || alert "case $p is not built (python3 ops/arvar_build.py): nothing started"
done
if ! grep -q "ARVAR ALL DONE" $L 2>/dev/null; then
  if ! tmux has-session -t "=$S" 2>/dev/null; then
    echo "$(stamp) waiting for a card with no compute process (order 3 5 4 1 6), one look every $((300 / SC)) s" >> $LOG
    g=""; until g=$(pick) && [ -n "$g" ]; do sleep $((300 / SC)); done
    n=$M/lane_run_$(date +%Y%m%d_%H%M%S).log                                  # a new log per start: the launcher refuses a log that carries a done-marker
    echo "$(stamp) GPU $g has no compute process: lane start through the launcher (log $n)" >> $LOG
    bash scripts/5_compute/run_after_hold.sh $S 6 $n "bash $E/arvar_lane.sh $g" >> $LOG 2>&1 || alert "the launcher refused the lane start (see $LOG)"
    sleep 5
  else echo "$(stamp) lane session $S is alive: waiting for its end" >> $LOG; fi
  while tmux has-session -t "=$S" 2>/dev/null; do sleep $((120 / SC)); done
  grep -q "ARVAR ALL DONE" $L 2>/dev/null || alert "the lane session ended without ARVAR ALL DONE in $L (a stop from outside?): look at the lane log, then start this script again"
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
echo "$(stamp) ARVAR START DONE" >> $LOG
