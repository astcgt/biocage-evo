#!/bin/bash
# ARDIAG driver (pre-registration results/method/fric/ARDIAG_PREREGISTRATION.md): trial A, then trial B, then trial C ONLY when neither A nor B ran its
# window to a normal end (mechanical test: resources_AR_left.json with "normal": true and no time-cap marker). One card, one trial at a time.
# The trigger is narrower than the read-out's 'resolved' on purpose (the driver does not read results): a window that gave an onset and then ended in
# error or at the cap is 'resolved' in the read-out and still lets trial C run. This costs time inside the registered bound; it cannot change the rule.
# usage (platform repository root, through scripts/5_compute/run_after_hold.sh with 6 threads): bash ../biocage-evo/ops/ardiag_start.sh <gpu>
# log: platform human_study/al_v2/pilot_ardiag_lane.log     last line: ARDIAG ALL DONE
E=$(dirname "$(readlink -f "$0")"); cd "$E/../../biocage_simulation_test_oct2026" || exit 1
G=$1; A=human_study/al_v2; L=$A/pilot_ardiag_lane.log
case "$G" in 1|3|4|5|6) ;; *) echo "usage: ardiag_start.sh <gpu 1|3|4|5|6>"; exit 2;; esac
grep -q "ARDIAG ALL DONE" $L 2>/dev/null && { echo "the study has run (ARDIAG ALL DONE in $L): refused"; exit 3; }
normal() { local f=$A/pilot_ardiag${1}r/p094/resources_AR_left.json; [ -f $f ] && grep -q '"normal": true' $f && [ ! -f $A/pilot_ardiag${1}r/p094/TIME_CAP_AR_left ]; }
bash "$E/ardiag_lane.sh" $G A
bash "$E/ardiag_lane.sh" $G B
if normal A || normal B; then echo "$(date '+%m-%d %H:%M') trial C not run: a window of trial A or B ended normally" >> $L
else bash "$E/ardiag_lane.sh" $G C; fi
echo "$(date '+%m-%d %H:%M') ARDIAG ALL DONE" >> $L
