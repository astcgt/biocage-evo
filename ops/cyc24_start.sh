#!/bin/bash
# CYC24 (pre-registration results/method/e10/CYC24_PREREGISTRATION.md; PI pending item 82, option 甲二): start the two lanes, one per design
# (ops/cyc24_lane.sh p094, ops/cyc24_lane.sh p110), each in its own tmux session biocage_cyc24_<p>. A lane waits by itself for disk space, a
# card, its placeholder in the shared scheduler and the 32-core quota, and carries its three segments to the end without a session.
# Refused when: the registration or a CYC24 program differs from the commit; a case is not built or a build gate failed; the study was read.
# Safe to run again (after a machine restart, or after a lane printed CYC24 LANE STOPPED and the cause was removed): a lane with its done
# line or with a live session is left alone; a started leg is never started twice (the lane's own rule).
# Hold (amendment 5, 2026-12-31): a file <platform>/human_study/al_v2/gap_1208/cyc24_hold_<p> keeps the lane of <p> from being started, by a
# person, by ops/resume_all.sh at a server start or by the foreman pass. It survives a machine restart. A person removes it when the lane may
# start (first line of the file = the condition).
# usage: bash ops/cyc24_start.sh            start what is not running
#        bash ops/cyc24_start.sh status     one block per design: last lane lines, markers, alerts; starts nothing
cd "$(dirname "$(readlink -f "$0")")/.." || exit 1
EVO=$PWD; PLAT=/raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026; G=$PLAT/human_study/al_v2/gap_1208; A=$PLAT/human_study/al_v2/pilot_cyc24G
REG=results/method/e10/CYC24_PREREGISTRATION.md; PROGS="ops/cyc24_build.py ops/cyc24_lane.sh ops/cyc24_start.sh ops/cyc24_read.py ops/cyc24_outside.py ops/relay_run.py ops/relayt_build.py ops/relayt_read.py methods/e10_cycles.py"
if [ "${1:-}" = status ]; then
  for p in p094 p110; do
    echo "== $p: tmux $(tmux has-session -t "=biocage_cyc24_$p" 2>/dev/null && echo alive || echo none); card $(cat $G/cyc24_gpu_$p 2>/dev/null || echo -)"
    tail -n 3 $G/lane_cyc24_$p.log 2>/dev/null | cut -c1-240
    ( cd $A/$p 2>/dev/null && ls | grep -E '^(started_at_|resources_|gate_S[0-9][b-z]?\.json|handover_S[0-9]\.json|TIME_CAP_|INTERRUPTED_|OUTSIDE_|ENDED_NO_RECORD_|WAIT_DISK|ALERT_)' | tr '\n' ' ' ); echo
  done
  [ -f results/method/e10/cyc24.json ] && echo "read: done" || echo "read: not done"
  exit 0
fi
[ $# -eq 0 ] || { echo "usage: bash ops/cyc24_start.sh [status]"; exit 2; }
for f in $REG $PROGS; do git ls-files --error-unmatch $f > /dev/null 2>&1 || { echo "$f is not in the repository: nothing started"; exit 1; }; done
git diff --quiet HEAD -- $REG $PROGS || { echo "the registration or a CYC24 program differs from the commit: nothing started"; exit 1; }
[ -f results/method/e10/cyc24.json ] && { echo "the study was read (results/method/e10/cyc24.json): nothing started"; exit 1; }
for p in p094 p110; do
  python3 -c "import json, sys; r = json.load(open('$A/$p/relay_legs.json')); sys.exit(0 if r.get('gates') and all(r['gates'].values()) and r.get('study') == 'CYC24' else 1)" 2>/dev/null \
    || { echo "$p: the case is not built or a build gate failed (ops/cyc24_build.py): nothing started"; exit 1; }
done
for p in p094 p110; do
  s=biocage_cyc24_$p
  grep -q "CYC24 LANE DONE $p" $G/lane_cyc24_$p.log 2>/dev/null && { echo "$p: the lane has its done line"; continue; }
  tmux has-session -t "=$s" 2>/dev/null && { echo "$p: the lane session exists"; continue; }
  [ -e $G/cyc24_hold_$p ] && { echo "$(date '+%m-%d %H:%M') $p: hold file $G/cyc24_hold_$p exists ($(head -c 160 $G/cyc24_hold_$p | head -n 1)): the lane is NOT started; a person removes the file" | tee -a $G/cyc24_start.log; continue; }
  tmux new-session -d -s $s "cd '$EVO' && bash ops/cyc24_lane.sh $p"
  echo "$(date '+%m-%d %H:%M') CYC24 lane $p started (tmux $s)" | tee -a $G/cyc24_start.log
done
echo "$(date '+%m-%d %H:%M') CYC24 START DONE" >> $G/cyc24_start.log
