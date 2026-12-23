#!/bin/bash
# Lane of the registrations V6W (dynamic steps of one design, from one saved state) and V6R (static release step of designs not
# computed before). Every GPU run goes through regrun.sh (one run per name) inside a hard time limit: the budget of v20_window.py
# is checked only between increments, so it does not bound one increment.
# usage: v06_block_lane.sh w <registration.md> <prefix> <marker directory> <no new leg after: epoch seconds> <limit per run, s> <case.feb> <start state.pt> <leg> [<leg> ...]
#        v06_block_lane.sh r <registration.md> <prefix> <marker directory> <no new design after: epoch seconds> <limit per run, s> <deck set directory> <design> [<design> ...]
# Legs of w (see v06w_window_read.py): d1 g t10 t100 n1 n2 fn hn. Listed increments of w: the first increment of the first dynamic
# step keeps the deck size (t 3 to 3.05: with 0.0125 or less this increment does not converge, development starts of 2026-12-23), then
# 0.0125 up to t 3.5 and 0.025 up to t 4 (hn: half of these after the first increment). Every leg of w runs with max_newton=240.
# Two lanes of one registration on two cards: the second with V06_NO_READ=1 and its own log (LOGF gets the suffix of V06_LANE);
# the first waits for the file named in V06_WAIT_FILE (the log of the second) before the read-out. Legs of r per design (see v06r_release_read.py): base c1 c2 fine tight; fine and tight on 0.005 from t 2 to 3.
# Before the call: export CUDA_VISIBLE_DEVICES (the card is chosen on the command line, not here).
set -u
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 CUBLAS_WORKSPACE_CONFIG=:4096:8
ROOT=$(cd "$(dirname "$0")/../.." && pwd); G=$ROOT/gpufe/verify/regrun.sh; PY=/opt/tljh/user/bin/python3
MODE=$1; R=$2; PRE=$3; S=$4; LAST=$5; TMO=$6; shift 6; mkdir -p "$S"; LOGF=$S/lane_$PRE${V06_LANE:-}.log
E=(res_abs=0 cycle_accept=3.1e-5 'friction_anchor="return_map_law"')
grid() { $PY -c "import sys; a,b,h=float(sys.argv[1]),float(sys.argv[2]),float(sys.argv[3]); n=round((b-a)/h); print(','.join('%.8g' % (a+h*k) for k in range(1,n)))" "$1" "$2" "$3"; }
run() { local name=$1; shift; timeout -k 30 "$TMO" bash "$G" "$R" "$name" v20_window.py "$@" > "$S/$name.out" 2>&1; echo "$name exit $? $(date '+%F %T')" >> "$LOGF"; }
late() { [ "$(date +%s)" -gt "$LAST" ]; }
echo "lane $MODE $PRE start $(date '+%F %T') card ${CUDA_VISIBLE_DEVICES:-unset} limit per run $TMO s" >> "$LOGF"
if [ "$MODE" = w ]; then
  CASE=$1; ST=$2; shift 2
  TP="[3.05,$(grid 3.05 3.5 0.0125),3.5,$(grid 3.5 4 0.025)]"; TP2="[3.05,$(grid 3.05 3.5 0.00625),3.5,$(grid 3.5 4 0.0125)]"; X=(max_newton=240)
  for leg in "$@"; do
    if late; then echo "${PRE}_$leg not started: after the time limit of the lane" >> "$LOGF"; continue; fi
    case $leg in
      d1)    O=("${E[@]}" deterministic=true "time_points=$TP");;
      g)     O=("${E[@]}" deterministic=true "time_points=$TP" stop_at=3.15);;
      t10)   O=("${E[@]}" deterministic=true "time_points=$TP" dtol=1e-4 etol=1e-3);;
      t100)  O=("${E[@]}" deterministic=true "time_points=$TP" dtol=1e-5 etol=1e-4);;
      n1|n2) O=("${E[@]}" "time_points=$TP");;
      fn)    O=(cycle_accept=3.1e-5 'friction_anchor="return_map_law"' "time_points=$TP");;
      hn)    O=("${E[@]}" "time_points=$TP2");;
      *) echo "unknown leg $leg" >> "$LOGF"; continue;;
    esac
    run "${PRE}_$leg" "$CASE" 100000 "${PRE}_$leg" "resume=\"$ST\"" balance=1 "${X[@]}" "${O[@]}"
  done
  if [ -z "${V06_NO_READ:-}" ]; then                                   # a second lane of the same registration (other card) leaves the read-out to the first
    while [ -n "${V06_WAIT_FILE:-}" ] && ! grep -q ALLDONE "$V06_WAIT_FILE" 2>/dev/null; do sleep 20; done
    timeout -k 30 600 bash "$G" "$R" "${PRE}_read" v06w_window_read.py "$PRE" > "$S/${PRE}_read.out" 2>&1; echo "${PRE}_read exit $? $(date '+%F %T')" >> "$LOGF"
  fi
elif [ "$MODE" = r ]; then
  SET=$1; shift; TPF="[$(grid 2 3 0.005)]"
  for D in "$@"; do
    if late; then echo "$D not started: after the time limit of the lane" >> "$LOGF"; continue; fi
    CASE=$SET/$D/w_extension/case.feb; ST=$ROOT/results/gpufe_verify/v2/runs/${PRE}_${D}_base/snap_t2.pt
    run "${PRE}_${D}_base" "$CASE" 100000 "${PRE}_${D}_base" "${E[@]}" deterministic=true 'snap=[2]' stop_at=2
    [ -f "$ST" ] || { echo "$D: no state at t 2, the other legs are not run" >> "$LOGF"; continue; }
    run "${PRE}_${D}_c1"    "$CASE" 100000 "${PRE}_${D}_c1"    "resume=\"$ST\"" "${E[@]}" deterministic=true stop_at=3
    run "${PRE}_${D}_c2"    "$CASE" 100000 "${PRE}_${D}_c2"    "resume=\"$ST\"" "${E[@]}" deterministic=true stop_at=3
    run "${PRE}_${D}_fine"  "$CASE" 100000 "${PRE}_${D}_fine"  "resume=\"$ST\"" "${E[@]}" deterministic=true stop_at=3 "time_points=$TPF"
    run "${PRE}_${D}_tight" "$CASE" 100000 "${PRE}_${D}_tight" "resume=\"$ST\"" "${E[@]}" deterministic=true stop_at=3 "time_points=$TPF" dtol=1e-4 etol=1e-3
  done
  timeout -k 30 600 bash "$G" "$R" "${PRE}_read" v06r_release_read.py "$PRE" "$@" > "$S/${PRE}_read.out" 2>&1; echo "${PRE}_read exit $? $(date '+%F %T')" >> "$LOGF"
fi
echo ALLDONE >> "$LOGF"
