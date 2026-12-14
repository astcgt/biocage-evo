#!/bin/bash
# REL56: increment cap of the C3 release step on three step-release designs (pre-registration results/method/fric/REL56_PREREGISTRATION.md; PI pending item 56 甲).
# One lane = one GPU and a list of <design>:<arm> items, in order. Per item: (1) insertion of human_study/al_v2/pilot_rel56<arm>/<design> (h18; the class
# declares restart_env, so h31 stops after the insertion and writes the t 3.5 checkpoint), (2) h47 build of the window case pilot_rel56<arm>r/<design> with
# the keys of the stored verdict set pilot_mu03r (stick memory on, relative drive, window_min_residual 1e-4, quasi-Newton default; d, e add window_dt 0.05
# so that only the release-step increment differs), (3) the two windows (h47 run). Production binary (cbuild), no stick memory in the parent (as pilot_mu03).
# Restart-safe and ONE run per step: a started step without an end record is marked interrupted and NOT rerun. 6-hour cap per window (TIME_CAP_<window>).
# usage: rel56_lane.sh <gpu> <design>:<arm> [...]     log: platform human_study/al_v2/pilot_rel56_lanes.log
cd "$(dirname "$(readlink -f "$0")")/../../biocage_simulation_test_oct2026" || exit 1     # the platform repository beside this one
G=$1; shift; C=6; A=human_study/al_v2
exec >> $A/pilot_rel56_lanes.log 2>&1
stamp() { date '+%m-%d %H:%M'; }
for it in "$@"; do
  p=${it%%:*}; k=${it##*:}
  I=$A/pilot_rel56$k; W=$A/pilot_rel56${k}r; unset BIOCAGE_FEBIO BIOCAGE_RIGID_STATIC_REST; export BIOCAGE_STICK_MEMORY=0; WK=
  case $k in d|e) WK=window_dt=0.05;; esac
  if ! ls $I/${p}_gpu*/resources.json > /dev/null 2>&1; then
    if ls -d $I/${p}_gpu* > /dev/null 2>&1; then echo "$(stamp) $p $k insertion was started and has no end record: interrupted, NOT rerun"; continue; fi
    bash scripts/5_compute/wait_quota.sh $C; echo "$(stamp) $p $k insertion start on GPU $G"
    until python scripts/5_compute/h18_run_gpu_case.py $G $I/$p $C; [ $? -ne 3 ]; do sleep 600; bash scripts/5_compute/wait_quota.sh $C; done
    echo "$(stamp) $p $k insertion ended: $(tr -d '\n ' < $(ls $I/${p}_gpu*/resources.json | head -1) | cut -c1-160)"
  fi
  src=$(ls -d $I/${p}_gpu* | head -1)
  if [ ! -f $src/case.dmp ]; then echo "$(stamp) $p $k no checkpoint after the insertion: arm not computable (insertion)"; continue; fi
  unset BIOCAGE_FEBIO BIOCAGE_RIGID_STATIC_REST BIOCAGE_STICK_MEMORY          # the windows take their environment from the window class (h47)
  if [ ! -f $W/$p/preflight.json ]; then
    python scripts/5_compute/h47_restart_pilot.py build $W/$p $src 'restart_env={"BIOCAGE_STICK_MEMORY": "1"}' window_min_residual=0.0001 'window_drive_mode="rigid_relative"' $WK \
      || { echo "$(stamp) $p $k window build REFUSED: skipped"; continue; }
  fi
  for w in extension flexion; do
    sfx=_$w; [ $w = extension ] && sfx=
    [ -f $W/$p/resources$sfx.json ] && continue
    [ -f $W/$p/started_at$sfx ] && { echo "$(stamp) $p $k $w was started and has no end record: interrupted, NOT rerun"; touch $W/$p/INTERRUPTED_not_rerun_$w; continue; }
    bash scripts/5_compute/wait_quota.sh $C; echo "$(stamp) $p $k $w start on GPU $G"
    timeout -s TERM 21600 python scripts/5_compute/h47_restart_pilot.py run $W/$p $G $C $w; rc=$?
    if [ $rc -eq 124 ]; then
      for q in $(pgrep -u "$(id -u)" -x febio4); do [ "$(readlink /proc/$q/cwd)" = "$PWD/$W/$p/w_$w" ] && kill $q; done
      echo "$(stamp) $p $k $w stopped at the 6-hour cap"; touch $W/$p/TIME_CAP_$w
    fi
    echo "$(stamp) $p $k $w ended (h47 exit $rc): $(tr -d '\n ' < $W/$p/resources$sfx.json 2>/dev/null | cut -c1-140)"
  done
done
echo "$(stamp) LANE DONE gpu $G: $*"; touch $A/pilot_rel56_lane_gpu${G}_$(echo "$*" | tr ' :' '_-').done
