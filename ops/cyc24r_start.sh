#!/bin/bash
# CYC24R (pre-registration results/method/e10/CYC24R_PREREGISTRATION.md): start the one lane (ops/cyc24r_lane.sh, tmux biocage_cyc24r_p110). Nobody but a
# person calls this program: it is in no resume program, and the hold file keeps it from starting anything.
# Nothing is started unless ALL hold:
#   - the registration and the programs are those of the commit
#   - start conditions 1 to 4 (ops/cyc24r_read.py --conditions: CYC24 read and audited, p110 沒有答案 there, segment 1 reproduced, segments 1, 2 gated)
#   - the case is built and every build gate holds (ops/cyc24r_build.py); the study was not read
#   - the hold file human_study/al_v2/gap_1208/cyc24r_hold_p110 is gone (a person removes it after conditions 1 to 6)
#   - the file human_study/al_v2/gap_1208/cyc24r_memory_guard_ok is there and not empty: written by a person, it names the record of the settled and
#     walked card-memory guard (PI pending item 112 B). This program does not know the guard and does not check it.
# usage: bash ops/cyc24r_start.sh            bash ops/cyc24r_start.sh status (starts nothing, asks no card)
# Walk: CYC24R_WALK=<tree> leaves out the commit check, the conditions and tmux: it prints "would start" instead. Never with the platform repository.
cd "$(dirname "$(readlink -f "$0")")/.." || exit 1
EVO=$PWD; REAL=/raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026; PLAT=$REAL; W=""
if [ -n "${CYC24R_WALK:-}" ]; then PLAT=$(readlink -f "$CYC24R_WALK"); W=1; [ -n "$PLAT" ] && [ "$PLAT" != "$REAL" ] || { echo "CYC24R_WALK needs a tree that is not the platform repository"; exit 2; }; fi
G=$PLAT/human_study/al_v2/gap_1208; CD=$PLAT/human_study/al_v2/pilot_cyc24G/p110r; S=biocage_cyc24r_p110; OUT=results/method/e10/cyc24r.json
REG=results/method/e10/CYC24R_PREREGISTRATION.md
PROGS="ops/cyc24r_build.py ops/cyc24r_lane.sh ops/cyc24r_start.sh ops/cyc24r_read.py ops/cyc24_read.py ops/cyc24_outside.py ops/relay_run.py ops/relayt_read.py methods/e10_cycles.py"
if [ "${1:-}" = status ]; then
  echo "lane session: $(tmux has-session -t "=$S" 2>/dev/null && echo alive || echo none); hold file: $([ -e $G/cyc24r_hold_p110 ] && echo there || echo none); memory guard file: $([ -s $G/cyc24r_memory_guard_ok ] && echo there || echo none)"
  [ -d $CD ] && ( cd $CD && ls | grep -E '^(started_at_|resources_|gate_S3[b-z]?\.json|TIME_CAP_|INTERRUPTED_|OUTSIDE_|ENDED_NO_RECORD_|WAIT_DISK|ALERT_)' | tr '\n' ' ' ) || echo -n "case not built"; echo
  tail -n 3 $G/lane_cyc24r_p110.log 2>/dev/null | cut -c1-240; [ -f $OUT ] && echo "read: done" || echo "read: not done"; exit 0
fi
[ $# -eq 0 ] || { echo "usage: bash ops/cyc24r_start.sh [status]"; exit 2; }
no() { echo "$1: nothing started"; exit 1; }
if [ -z "$W" ]; then
  for f in $REG $PROGS; do git ls-files --error-unmatch $f > /dev/null 2>&1 || no "$f is not in the repository"; done
  git diff --quiet HEAD -- $REG $PROGS || no "the registration or a CYC24R program differs from the commit"
  [ -f $OUT ] && no "the study was read ($OUT)"
  c=$(python3 ops/cyc24r_read.py --conditions) || no "start conditions 1 to 4: $c"
fi
python3 -c "import json, sys; r = json.load(open('$CD/relay_legs.json')); sys.exit(0 if r.get('study') == 'CYC24R' and r.get('gates') and all(r['gates'].values()) else 1)" 2>/dev/null || no "the case is not built or a build gate failed (ops/cyc24r_build.py)"
[ -e $G/cyc24r_hold_p110 ] && no "the hold file $G/cyc24r_hold_p110 is there"
[ -s $G/cyc24r_memory_guard_ok ] || no "the card-memory guard (PI pending item 112 B) is not recorded in $G/cyc24r_memory_guard_ok"
grep -q "CYC24R LANE DONE" $G/lane_cyc24r_p110.log 2>/dev/null && no "the lane has its done line"
[ -n "$W" ] && { echo "would start"; exit 0; }
tmux has-session -t "=$S" 2>/dev/null && no "the lane session exists"
tmux new-session -d -s $S "cd '$EVO' && bash ops/cyc24r_lane.sh" && echo "$(date '+%m-%d %H:%M') CYC24R lane started (tmux $S)" | tee -a $G/cyc24r_start.log
