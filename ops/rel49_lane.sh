#!/bin/bash
# FEBio test of the C3 release step, one design (pre-registration results/method/fric/REL49_PREREGISTRATION.md; PI pending items 48 and 49).
# One lane = one GPU and a list of arms, in order. Per arm: (1) insertion of human_study/al_v2/pilot_rel49<arm>/p014 (h18; the class declares
# restart_env, so h31 stops after the insertion and writes the t 3.5 checkpoint), (2) h47 build of the window case pilot_rel49<arm>r/p014 from that
# run with the production window keys, (3) the two windows (h47 run). Binary and environment per arm:
#   b d e  production binary (cbuild), no stick memory            s G Gd  cbuild_fric, stick memory on
#   k0 k1  test binary third_party/FEBio_rk9 (cbuild_fric + patch 9), stick memory off, BIOCAGE_RIGID_STATIC_REST = 0 / 1
# Restart-safe and ONE run per step: a started step without an end record is marked interrupted and NOT rerun.
# usage: rel49_lane.sh <gpu> <arm> [<arm> ...]     log: platform human_study/al_v2/pilot_rel49_lanes.log
cd "$(dirname "$(readlink -f "$0")")/../../biocage_simulation_test_oct2026" || exit 1     # the platform repository beside this one
G=$1; shift; C=6; A=human_study/al_v2; p=p014
exec >> $A/pilot_rel49_lanes.log 2>&1
stamp() { date '+%m-%d %H:%M'; }
for k in "$@"; do
  I=$A/pilot_rel49$k; W=$A/pilot_rel49${k}r; unset BIOCAGE_FEBIO BIOCAGE_RIGID_STATIC_REST; export BIOCAGE_STICK_MEMORY=0; WK=
  case $k in
    s|G|Gd) export BIOCAGE_FEBIO=$PWD/third_party/FEBio/cbuild_fric/bin/febio4 BIOCAGE_STICK_MEMORY=1;;
    k0) export BIOCAGE_FEBIO=$PWD/third_party/FEBio_rk9/bin/febio4 BIOCAGE_RIGID_STATIC_REST=0;;
    k1) export BIOCAGE_FEBIO=$PWD/third_party/FEBio_rk9/bin/febio4 BIOCAGE_RIGID_STATIC_REST=1;;
  esac
  case $k in d|e|Gd) WK=window_dt=0.05;; esac
  if ! ls $I/${p}_gpu*/resources.json > /dev/null 2>&1; then
    if ls -d $I/${p}_gpu* > /dev/null 2>&1; then echo "$(stamp) $k insertion was started and has no end record: interrupted, NOT rerun"; continue; fi
    bash scripts/5_compute/wait_quota.sh $C; echo "$(stamp) $k insertion start on GPU $G (binary ${BIOCAGE_FEBIO:-cbuild}, stick memory $BIOCAGE_STICK_MEMORY, rigid rest ${BIOCAGE_RIGID_STATIC_REST:-unset})"
    until python scripts/5_compute/h18_run_gpu_case.py $G $I/$p $C; [ $? -ne 3 ]; do sleep 600; bash scripts/5_compute/wait_quota.sh $C; done
    echo "$(stamp) $k insertion ended: $(tr -d '\n ' < $(ls $I/${p}_gpu*/resources.json | head -1) | cut -c1-160)"
  fi
  src=$(ls -d $I/${p}_gpu* | head -1)
  if [ ! -f $src/case.dmp ]; then echo "$(stamp) $k no checkpoint after the insertion: arm not computable (insertion)"; continue; fi
  unset BIOCAGE_FEBIO BIOCAGE_RIGID_STATIC_REST BIOCAGE_STICK_MEMORY          # the windows take their environment from the window class (h47)
  if [ ! -f $W/$p/preflight.json ]; then
    python scripts/5_compute/h47_restart_pilot.py build $W/$p $src 'restart_env={"BIOCAGE_STICK_MEMORY": "1"}' window_min_residual=0.0001 'window_drive_mode="rigid_relative"' window_max_ups=0 $WK \
      || { echo "$(stamp) $k window build REFUSED: skipped"; continue; }
  fi
  for w in extension flexion; do
    sfx=_$w; [ $w = extension ] && sfx=
    [ -f $W/$p/resources$sfx.json ] && continue
    [ -f $W/$p/started_at$sfx ] && { echo "$(stamp) $k $w was started and has no end record: interrupted, NOT rerun"; touch $W/$p/INTERRUPTED_not_rerun_$w; continue; }
    bash scripts/5_compute/wait_quota.sh $C; echo "$(stamp) $k $w start on GPU $G"
    timeout -s TERM 21600 python scripts/5_compute/h47_restart_pilot.py run $W/$p $G $C $w; rc=$?
    if [ $rc -eq 124 ]; then
      for q in $(pgrep -u "$(id -u)" -x febio4); do [ "$(readlink /proc/$q/cwd)" = "$PWD/$W/$p/w_$w" ] && kill $q; done
      echo "$(stamp) $k $w stopped at the 6-hour cap"; touch $W/$p/TIME_CAP_$w
    fi
    echo "$(stamp) $k $w ended (h47 exit $rc): $(tr -d '\n ' < $W/$p/resources$sfx.json 2>/dev/null | cut -c1-140)"
  done
done
echo "$(stamp) LANE DONE gpu $G: $*"; touch $A/pilot_rel49_lane_gpu${G}_$(echo "$*" | tr ' ' '_').done
