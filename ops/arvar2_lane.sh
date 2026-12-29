#!/bin/bash
# ARVAR2 lane (pre-registration results/method/fric/ARVAR2_PREREGISTRATION.md; platform pending item 107, option A): TWO friction ramp windows in the
# FACET VARIANT of ARVAR (facet cartilage E 30 MPa, facet contact pure penalty, one-way search): p110 flexion and p036 LB_left, the motions behind
# the lower bounds of these two designs in the official model. Nothing is built here: the insertion checkpoints (set pilot_arvar) and the window
# cases (set pilot_arvarr, built by h47 during ARVAR) are the ones ARVAR left; a window case without its preflight record is NOT run.
# ONE lane, one step at a time, 6 threads, one card per step. Fixed order (STEPS below): p110 flexion, p036 LB_left.
# Bounds, executed here and not by a person (same rules as ops/arvar_lane.sh; the functions used() ... refresh() and win() are that file's text):
#   - a time cap per step (seconds, in STEPS). A step stopped at its cap gets the marker TIME_CAP_<window> and is "no answer", not a failure.
#   - the study budget of 16 GPU hours (BUDGET seconds of solver wall time on a card), ledger gap_1208/arvar2/gpu_seconds.tsv (START charged at the
#     cap, END = the seconds used); a step whose cap does not fit into what is left is NOT started (marker BUDGET_SKIP_<window>).
#   - ONE start per step: a started step without an end record is marked interrupted and NOT rerun.
# Card: a card with NO compute process, the card of the step before first, then 3 5 4 1 6; never GPU 0 or GPU 2. No card: the lane waits and looks
# every 300 s. wait_quota.sh guards the 32-core quota before every start; the card is chosen after that wait, under the shared card lock
# human_study/al_v2/gap_1208/card_pick.lock (held until this lane's solver shows on the card, at most 180 s).
# h47 refuses a start without a valid h24 preflight; the lane then refreshes the check and tries again (at most 12 times, 10 min apart).
# usage (platform repository root, through scripts/5_compute/run_after_hold.sh with 6 threads; ops/arvar2_start.sh does this):
#   bash ../biocage-evo/ops/arvar2_lane.sh [first card 1|3|4|5|6]
# log: platform human_study/al_v2/pilot_arvar2_lane.log     last line: ARVAR2 ALL DONE
# ARVAR_PLATFORM (a folder that holds the file THIS_IS_A_STAND_IN) is for the walk on stand-ins only: stand-in launchers, times divided by ARVAR_STANDIN_DIV.
E=$(dirname "$(readlink -f "$0")"); SC=1
if [ -n "$ARVAR_PLATFORM" ]; then [ -f "$ARVAR_PLATFORM/THIS_IS_A_STAND_IN" ] || { echo "ARVAR_PLATFORM is set and is not a stand-in folder: refused"; exit 2; }; SC=${ARVAR_STANDIN_DIV:-1}; fi
cd "${ARVAR_PLATFORM:-$E/../../biocage_simulation_test_oct2026}" || exit 1
C=6; BUDGET=$((57600 / SC)); HOLD=$((180 / SC)); POLL=5; [ $SC -gt 1 ] && POLL=1; A=human_study/al_v2; LOCK=$A/gap_1208/card_pick.lock; I=$A/pilot_arvar; WS=$A/pilot_arvarr; M=$A/gap_1208/arvar2; L=$A/pilot_arvar2_lane.log; LEDGER=$M/gpu_seconds.tsv
STEPS="win:p110:flexion:24300 win:p036:LB_left:7560"
LAST=""; case "${1:-}" in 1|3|4|5|6) LAST=$1;; "") ;; *) echo "usage: arvar2_lane.sh [first card 1|3|4|5|6]"; exit 2;; esac
sum=0; for s in $STEPS; do sum=$((sum + ${s##*:})); done
[ $sum -le 57600 ] || { echo "the caps of the steps add up to $sum s, more than the registered 57600 s: refused"; exit 2; }
mkdir -p $M; grep -q "ARVAR2 ALL DONE" $L 2>/dev/null && { echo "the study has run (ARVAR2 ALL DONE in $L): refused"; exit 3; }
exec >> $L 2>&1
stamp() { date '+%m-%d %H:%M'; }
used() { [ -f $LEDGER ] || { echo 0; return; }; awk '$1 == "START" || $1 == "END" { c[$2] = $4 } END { s = 0; for (k in c) s += c[k]; printf "%d\n", s + 0.999 }' $LEDGER; }
free() { local out; out=$(nvidia-smi -i $1 --query-compute-apps=pid --format=csv,noheader 2>/dev/null) || return 1; [ -z "$out" ]; }
pick() { local c; for c in $LAST 3 5 4 1 6; do free $c && { echo $c; return; }; done; }
takecard() {   # sets G: a card with no compute process, chosen under the card lock. The lock (fd 8) stays held: the caller hands it to release_when_seen
  local told=""
  while :; do
    bash scripts/5_compute/wait_quota.sh $C
    exec 8>> $LOCK
    if ! flock -w $((900 / SC)) 8; then exec 8>&-; echo "$(stamp) the card lock $LOCK was not free for $((900 / SC)) s: trying again"; continue; fi
    G=$(pick); [ -n "$G" ] && break
    exec 8>&-
    [ -z "$told" ] && echo "$(stamp) no card without a compute process (order 3 5 4 1 6): the lane waits, one look every $((300 / SC)) s"; told=1; sleep $((300 / SC))
  done
  LAST=$G
}
release_when_seen() {   # release_when_seen <run folder of the step>: a background watcher keeps the card lock until this lane's solver shows on GPU $G, at most HOLD s
  local d=$PWD/$1 g=$G t0 q; t0=$(date +%s)
  ( while [ $(( $(date +%s) - t0 )) -lt $HOLD ]; do
      for q in $(nvidia-smi -i $g --query-compute-apps=pid --format=csv,noheader 2>/dev/null); do [ "$(readlink /proc/$q/cwd 2>/dev/null)" = "$d" ] && exit 0; done
      sleep $POLL
    done ) &
  exec 8>&-          # the lane's own copy is closed: the solver does not inherit the lock, the watcher alone holds it
}
fits() { [ $(( $(used) + $1 )) -le $BUDGET ]; }
stop_solver() { local q; for q in $(pgrep -u "$(id -u)" -x febio4); do [ "$(readlink /proc/$q/cwd)" = "$PWD/$1" ] && kill $q; done; }
refresh() { python -c "import sys; sys.path.insert(0, 'scripts/5_compute'); import h24_preflight as h; h.valid('$1') or print('preflight refreshed', h.check('$1')['ok'])"; }

win() {   # win <design> <window> <cap s>
  local p=$1 w=$2 cap=$3 W=$WS/$1 sfx=_$2 src rc tries=0 t0
  src=$(ls -d $I/${p}_gpu* 2>/dev/null | head -1)
  # the insertion reached its end only when its own log says so by name, with the checkpoint (QA D-20261223-71; the audited test of ops/f13fric_read.py, which writes nothing)
  if [ -z "$src" ] || ! python3 "$E/f13fric_read.py" reached $src > /dev/null; then echo "$(stamp) $p $w NOT run: the insertion did not end normally with a checkpoint"; return; fi
  [ -f $src/windows_skipped.json ] || { echo "$(stamp) $p $w NOT run: the insertion step did not stop before the windows (no windows_skipped.json)"; return; }
  [ -f $W/preflight.json ] || { echo "$(stamp) $p $w NOT run: the window case of ARVAR is not there (no preflight record in $W); ARVAR2 builds nothing"; return; }
  [ -f $W/resources$sfx.json ] && { echo "$(stamp) $p $w already has an end record"; return; }
  [ -f $W/TIME_CAP_$w ] && { echo "$(stamp) $p $w was stopped at its time cap earlier: NOT rerun"; return; }
  if [ -f $W/started_at$sfx ]; then echo "$(stamp) $p $w was started and has no end record: interrupted, NOT rerun"; touch $W/INTERRUPTED_not_rerun_$w; return; fi
  if ! fits $cap; then echo "$(stamp) $p $w NOT started: its cap ($cap s) does not fit into the budget (used $(used) of $BUDGET s)"; touch $W/BUDGET_SKIP_$w; return; fi
  while :; do
    takecard; echo "$(stamp) $p $w start on GPU $G (cap $cap s; used $(used) of $BUDGET s)"
    echo "START win_${p}_$w $(date +%s) $cap" >> $LEDGER; t0=$(date +%s); release_when_seen $W/w_$w
    timeout -s TERM $cap python scripts/5_compute/h47_restart_pilot.py run $W $G $C $w; rc=$?
    [ -f $W/started_at$sfx ] && break
    echo "END win_${p}_$w $(date +%s) 0" >> $LEDGER                            # h47 refused before the start (no valid preflight, too few idle cores): nothing ran
    tries=$((tries+1)); echo "$(stamp) $p $w not started (h47 exit $rc, refused before the start): retry $tries of 12 in 10 min"
    [ $tries -ge 12 ] && { echo "$(stamp) $p $w gave up: never started"; touch $W/NOT_STARTED_$w; return; }
    refresh $W; sleep $((600 / SC))
  done
  if [ $rc -eq 124 ]; then
    stop_solver $W/w_$w; echo "END win_${p}_$w $(date +%s) $cap" >> $LEDGER
    echo "$(stamp) $p $w stopped at the time cap ($cap s)"; touch $W/TIME_CAP_$w
  else echo "END win_${p}_$w $(date +%s) $(( $(date +%s) - t0 ))" >> $LEDGER; fi
  [ -f $W/resources$sfx.json ] && echo "$(stamp) $p $w ended (h47 exit $rc): $(tr -d '\n ' < $W/resources$sfx.json | cut -c1-140)"
}

echo "$(stamp) ARVAR2 lane start (budget $BUDGET s, used $(used) s; caps add up to $sum s)"
for s in $STEPS; do
  IFS=: read -r kind p w cap <<< "$s"; cap=$((cap / SC))
  win $p $w $cap
done
echo "$(stamp) ARVAR2 used $(used) s of $BUDGET s"
echo "$(stamp) ARVAR2 ALL DONE"
