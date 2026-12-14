#!/bin/bash
# G56: process-G recompute of the step-release designs (pre-registration results/method/fric/G56_PREREGISTRATION.md; PI pending item 56, rule
# triggered by REL56). One lane = one GPU and a list of <design>:<arm> items (arm G or Gd), in order. Per item: (1) process-G insertion of
# human_study/al_v2/pilot_g56<arm>/<design> (h18 with cbuild_fric and stick memory on = the pilot_mu03G / physio_relG convention; the class declares
# restart_env, so h31 stops after the insertion and writes the t 3.5 checkpoint), (2) h47 build of the window case pilot_g56<arm>r/<design> with the
# full-Newton route-E window keys of pilot_mu03GrN (stick memory on, relative drive, window_min_residual 1e-4, window_max_ups 0; Gd adds window_dt 0.05
# so that only the release-step increment differs), (3) the two windows. (4) Arm G only: a window that did not end normally (error end, 6-hour cap)
# gets ONE small-step window from the same checkpoint (pilot_g56Grdt = pilot_mu03Grdt keys, window_dt 0.005; pending item 39 b, MU03_DT_STEP).
# Design p014 has a finished process-G parent and full-Newton windows from REL49 (pilot_rel49G / pilot_rel49Gr): item p014:G reuses them, no rerun.
# Restart-safe and ONE run per step: a started step without an end record is marked interrupted and NOT rerun. 6-hour cap per window.
# usage: g56_lane.sh <gpu> <design>:<arm> [...]     log: platform human_study/al_v2/pilot_g56_lanes.log
cd "$(dirname "$(readlink -f "$0")")/../../biocage_simulation_test_oct2026" || exit 1     # the platform repository beside this one
G=$1; shift; C=6; A=human_study/al_v2
exec >> $A/pilot_g56_lanes.log 2>&1
stamp() { date '+%m-%d %H:%M'; }
WKEYS=('restart_env={"BIOCAGE_STICK_MEMORY": "1"}' window_min_residual=0.0001 'window_drive_mode="rigid_relative"')
runwin() {   # runwin <window case dir> <window> -> 0 normal end; 1 error end or 6-hour cap; 2 never started (h47 refused); 3 interrupted earlier
  local W=$1 w=$2 sfx=_$2 rc tries=0; [ $w = extension ] && sfx=
  if [ -f $W/resources$sfx.json ]; then grep -q '"normal": true' $W/resources$sfx.json && [ ! -f $W/TIME_CAP_$w ] && return 0; return 1; fi
  if [ -f $W/started_at$sfx ]; then echo "$(stamp) $W $w was started and has no end record: interrupted, NOT rerun"; touch $W/INTERRUPTED_not_rerun_$w; return 3; fi
  while :; do
    bash scripts/5_compute/wait_quota.sh $C; echo "$(stamp) $W $w start on GPU $G"
    timeout -s TERM 21600 python scripts/5_compute/h47_restart_pilot.py run $W $G $C $w; rc=$?
    [ -f $W/started_at$sfx ] && break
    # 2026-12-15 (QA D-20261215-17): h47 refused BEFORE the start (no valid preflight, or not enough idle cores): the window was never run, so it is
    # not a failed window and gets no small-step replacement. Refresh the preflight if a gate file changed, wait, retry (at most 36 times = 6 h).
    tries=$((tries+1)); echo "$(stamp) $W $w not started (h47 exit $rc, refused before the start): retry $tries of 36 in 10 min"
    [ $tries -ge 36 ] && { echo "$(stamp) $W $w gave up: never started"; touch $W/NOT_STARTED_$w; return 2; }
    python -c "import sys; sys.path.insert(0, 'scripts/5_compute'); import h24_preflight as h; h.valid('$W') or print('preflight refreshed', h.check('$W')['ok'])"
    sleep 600
  done
  if [ $rc -eq 124 ]; then
    for q in $(pgrep -u "$(id -u)" -x febio4); do [ "$(readlink /proc/$q/cwd)" = "$PWD/$W/w_$w" ] && kill $q; done
    echo "$(stamp) $W $w stopped at the 6-hour cap"; touch $W/TIME_CAP_$w
  fi
  echo "$(stamp) $W $w ended (h47 exit $rc): $(tr -d '\n ' < $W/resources$sfx.json 2>/dev/null | cut -c1-140)"
  [ -f $W/resources$sfx.json ] && grep -q '"normal": true' $W/resources$sfx.json && [ ! -f $W/TIME_CAP_$w ] && return 0
  return 1
}
for it in "$@"; do
  p=${it%%:*}; k=${it##*:}; WK=; [ $k = Gd ] && WK=window_dt=0.05
  I=$A/pilot_g56$k; W=$A/pilot_g56${k}r/$p
  if [ $p = p014 ] && [ $k = G ]; then I=$A/pilot_rel49G; W=$A/pilot_rel49Gr/p014; fi      # REL49 finished step, reused
  export BIOCAGE_FEBIO=$PWD/third_party/FEBio/cbuild_fric/bin/febio4 BIOCAGE_STICK_MEMORY=1; unset BIOCAGE_RIGID_STATIC_REST
  if ! ls $I/${p}_gpu*/resources.json > /dev/null 2>&1; then
    if ls -d $I/${p}_gpu* > /dev/null 2>&1; then echo "$(stamp) $p $k insertion was started and has no end record: interrupted, NOT rerun"; continue; fi
    bash scripts/5_compute/wait_quota.sh $C; echo "$(stamp) $p $k insertion start on GPU $G"
    until python scripts/5_compute/h18_run_gpu_case.py $G $I/$p $C; [ $? -ne 3 ]; do sleep 600; bash scripts/5_compute/wait_quota.sh $C; done
    echo "$(stamp) $p $k insertion ended: $(tr -d '\n ' < $(ls $I/${p}_gpu*/resources.json | head -1) | cut -c1-160)"
  fi
  src=$(ls -d $I/${p}_gpu* | head -1)
  if [ ! -f $src/case.dmp ]; then echo "$(stamp) $p $k no checkpoint after the insertion: not computable (insertion)"; continue; fi
  unset BIOCAGE_FEBIO BIOCAGE_RIGID_STATIC_REST BIOCAGE_STICK_MEMORY          # the windows take their environment from the window class (h47)
  if [ ! -f $W/preflight.json ]; then
    python scripts/5_compute/h47_restart_pilot.py build $W $src "${WKEYS[@]}" window_max_ups=0 $WK || { echo "$(stamp) $p $k window build REFUSED: skipped"; continue; }
  fi
  for w in extension flexion; do
    runwin $W $w; rc=$?
    [ $rc -eq 1 ] && [ $k = G ] || continue                                    # small-step window only after an error end or the 6-hour cap
    D=$A/pilot_g56Grdt/$p
    if [ ! -f $D/preflight.json ]; then
      python scripts/5_compute/h47_restart_pilot.py build $D $src "${WKEYS[@]}" window_dt=0.005 || { echo "$(stamp) $p small-step window build REFUSED"; continue; }
    fi
    echo "$(stamp) $p $w: full-Newton window without a normal end -> one small-step window"; runwin $D $w
  done
done
echo "$(stamp) LANE DONE gpu $G: $*"; touch $A/pilot_g56_lane_gpu${G}_$(echo "$*" | tr ' :' '_-' | cut -c1-120).done
