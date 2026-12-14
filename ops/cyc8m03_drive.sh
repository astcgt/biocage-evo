#!/bin/bash
# One lane of the mu 0.3 8-cycle campaign (pre-registration results/method/e10/CYC8M03_PREREGISTRATION.md): runs ops/cyc8m03_lane.sh
# for each design in turn on one GPU. Restart-safe: the lane script skips finished stages, so a relaunch of the whole list resumes.
# Log: platform human_study/al_v2/pilot_cyc8m03/lanes.log ("LANE <gpu> DONE" when the list is through).
# usage: cyc8m03_drive.sh <gpu> <cores> <design> [design ...]
G=$1; C=$2; shift 2
LOG=/raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026/human_study/al_v2/pilot_cyc8m03/lanes.log
for p in "$@"; do bash /raid/jupyter-alz.ee09/projects/claude-work/biocage-evo/ops/cyc8m03_lane.sh $G $C $p >> $LOG 2>&1; done
echo "$(date '+%m-%d %H:%M') LANE $G [$*] DONE" >> $LOG
