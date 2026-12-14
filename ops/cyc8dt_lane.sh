#!/bin/bash
# 8-cycle runs with window time step 0.005 (PI 2026-12-11, pending item 42 「依照建議」). Pre-registration
# results/method/e10/CYC8DT_PREREGISTRATION.md (commit cbcb607). Cases built with h47 build (classes pilot_cyc8m03rNdt / pilot_cyc8m03GNdt).
# ONE run per design, no continuation, no rerun (pre-registration): a lane that finds started_at_flexion without resources_flexion.json
# (interrupted run) writes that and stops. Time cap 7 days from the start: after it the run is stopped and recorded as not finished.
# usage: cyc8dt_lane.sh <gpu> <set> <design>     log: platform human_study/al_v2/pilot_cyc8m03rNdt/lanes.log
cd /raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026 || exit 1
G=$1; S=$2; p=$3; C=6; d=human_study/al_v2/$S/$p; LOG=human_study/al_v2/pilot_cyc8m03rNdt/lanes.log
stamp() { date '+%m-%d %H:%M'; }
exec >> $LOG 2>&1
[ -f $d/resources_flexion.json ] && { echo "$(stamp) $S/$p ended (seen on relaunch): $(tr -d '\n ' < $d/resources_flexion.json | cut -c1-120)"; exit 0; }
[ -f $d/started_at_flexion ] && { echo "$(stamp) $S/$p was started and has no end record: interrupted, NOT rerun (pre-registration: one run)"; touch $d/INTERRUPTED_not_rerun; exit 0; }
bash scripts/5_compute/wait_quota.sh $C
echo "$(stamp) $S/$p start on GPU $G"
timeout -s TERM 604800 python scripts/5_compute/h47_restart_pilot.py run $d $G $C flexion; rc=$?
if [ $rc -eq 124 ]; then
  for q in $(pgrep -u "$(id -u)" -x febio4); do [ "$(readlink /proc/$q/cwd)" = "$PWD/$d/w_flexion" ] && kill $q; done
  echo "$(stamp) $S/$p stopped at the 7-day cap: not finished"; touch $d/TIME_CAP_not_finished
fi
echo "$(stamp) $S/$p 8-cycle window ended (h47 exit $rc)"
