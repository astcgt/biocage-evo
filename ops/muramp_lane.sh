#!/bin/bash
# Friction ramp test MURAMP (pre-registration results/method/fric/MURAMP_PREREGISTRATION.md). One lane = one GPU and a list of designs, in order.
# Per design: (1) insertion with the ramp deck in <iset> (h18; the class declares restart_env, so h31 stops after the insertion and writes the t 3.5 checkpoint),
# (2) h47 build of the window case in <wset> from that run (deck must be byte-identical; h24 must pass), (3) the windows one by one (h47 run, route E, full Newton).
# Restart-safe: a finished insertion (resources.json), a built case (preflight.json) and a finished window (resources<_window>.json) are skipped.
# ONE run per window: a window with a start mark and no end record is marked INTERRUPTED_not_rerun_<window> and skipped (pre-registration).
# usage: muramp_lane.sh <gpu> <iset> <wset> "<windows>" <design> [<design> ...]     log: platform human_study/al_v2/<wset>/lanes.log
cd /raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026 || exit 1
G=$1; I=human_study/al_v2/$2; W=human_study/al_v2/$3; WINS=$4; shift 4; C=6
mkdir -p $W; exec >> $W/lanes.log 2>&1
stamp() { date '+%m-%d %H:%M'; }
for p in "$@"; do
  if ! ls $I/${p}_gpu*/resources.json > /dev/null 2>&1; then
    if ls -d $I/${p}_gpu* > /dev/null 2>&1; then echo "$(stamp) $p insertion was started and has no end record: interrupted, NOT rerun"; continue; fi
    bash scripts/5_compute/wait_quota.sh $C; echo "$(stamp) $p insertion start on GPU $G"
    until python scripts/5_compute/h18_run_gpu_case.py $G $I/$p $C; [ $? -ne 3 ]; do sleep 600; bash scripts/5_compute/wait_quota.sh $C; done
    echo "$(stamp) $p insertion ended: $(tr -d '\n ' < $(ls $I/${p}_gpu*/resources.json | head -1) | cut -c1-160)"
  fi
  src=$(ls -d $I/${p}_gpu* | head -1)
  if [ ! -f $src/case.dmp ]; then echo "$(stamp) $p no checkpoint after the insertion: design not computable (insertion)"; continue; fi
  if [ ! -f $W/$p/preflight.json ]; then
    python scripts/5_compute/h47_restart_pilot.py build $W/$p $src || { echo "$(stamp) $p window build REFUSED: skipped"; continue; }
  fi
  for w in $WINS; do
    sfx=_$w; [ $w = extension ] && sfx=
    [ -f $W/$p/resources$sfx.json ] && continue
    [ -f $W/$p/started_at$sfx ] && { echo "$(stamp) $p $w was started and has no end record: interrupted, NOT rerun"; touch $W/$p/INTERRUPTED_not_rerun_$w; continue; }
    bash scripts/5_compute/wait_quota.sh $C; echo "$(stamp) $p $w start on GPU $G"
    timeout -s TERM 21600 python scripts/5_compute/h47_restart_pilot.py run $W/$p $G $C $w; rc=$?
    if [ $rc -eq 124 ]; then
      for q in $(pgrep -u "$(id -u)" -x febio4); do [ "$(readlink /proc/$q/cwd)" = "$PWD/$W/$p/w_$w" ] && kill $q; done
      echo "$(stamp) $p $w stopped at the 6-hour cap"; touch $W/$p/TIME_CAP_$w
    fi
    echo "$(stamp) $p $w ended (h47 exit $rc): $(tr -d '\n ' < $W/$p/resources$sfx.json 2>/dev/null | cut -c1-140)"
  done
done
echo "$(stamp) LANE DONE gpu $G: $*"
