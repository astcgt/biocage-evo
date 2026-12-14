#!/bin/bash
# 8-cycle runs at mu 0.3 for the PASS designs (PI 2026-12-08, pending item 20 option A).
# Pre-registration: results/method/e10/CYC8M03_PREREGISTRATION.md (commit 5f0c025). Cases built by ops/cyc8m03_build.py.
# Same route as the mu 0.35 runs of 2026-11-22 (platform human_study/al_v2/pilot_cyc8v/lanes8.sh, ops/cyc8_lane.sh):
#  process G (pilot_cyc8m03GN/<p>): h18 with BIOCAGE_FEBIO = cbuild_fric + BIOCAGE_STICK_MEMORY = 1 (insertion + window in one run).
#  production: h18 insertion of pilot_cyc8m03/<p> (h31 skips the window: restart_env), then h47 build pilot_cyc8m03rN/<p>
#  (+ window_max_ups 0) from that checkpoint and h47 run of the cycle window (route E, stick-memory law).
# Restart-safe per stage (a relaunch never redoes a finished stage and never rebuilds a started window).
# Gate 1 (pre-registration) for p036 / p124: the window restart deck may differ from the mu 0.35 one only in fric_coeff.
# usage: cyc8m03_lane.sh <gpu> <cores> <design>
cd /raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026
G=$1; C=$2; p=$3; A=human_study/al_v2
stamp() { date '+%m-%d %H:%M'; }
# Foreman 12-09 14:5x: p111 / p131 were moved to lane GPU 6 (cyc8m03_drive.sh 6 6 p111 p131). The retire watcher's kill -STOP of the
# GPU 3 / GPU 5 drivers does not hold (tmux sends SIGCONT to a stopped pane process), so the old drivers would start these designs
# again on top of the live GPU 6 run. One-directional skip: only the old lanes skip them; lane GPU 6 runs them.
# Foreman 12-09 16:5x: p065 (tail of lane 3 [.. p110 p129 p065]) moved to its own lane GPU 6 (cyc8m03_drive.sh 6 6 p065); same skip.
# Foreman 12-09 17:5x: p131 (tail of lane 6 [p111 p131]) moved to its own lane GPU 3 (cyc8m03_drive.sh 3 6 p131); same skip on GPU 6.
# Foreman 12-09 19:5x: p101 (GN, tail of lane 5 [p124 p052 p067 p101]) moved to its own lane GPU 6 (cyc8m03_drive.sh 6 6 p101); same skip on GPU 5.
case "$G:$p" in 3:p111|5:p131|3:p065|5:p101) echo "$(stamp) $p moved to lane GPU 6, skipped on GPU $G"; exit 0;; 6:p131) echo "$(stamp) $p moved to lane GPU 3, skipped on GPU $G"; exit 0;; esac
if [ -d $A/pilot_cyc8m03GN/$p ]; then
  # done = h18 resources.json (written after h31 returns: insertion + window). Not the top-level case.log banner: that is the
  # insertion stage alone; the window logs to w_flexion/case.log (foreman 12-08 04:5x)
  [ -f $A/pilot_cyc8m03GN/${p}_gpu$G/resources.json ] && { echo "$(stamp) $p process-G 8-cycle run ended (seen on relaunch)"; exit 0; }
  bash scripts/5_compute/wait_quota.sh $C
  until BIOCAGE_FEBIO=$PWD/third_party/FEBio/cbuild_fric/bin/febio4 BIOCAGE_STICK_MEMORY=1 python scripts/5_compute/h18_run_gpu_case.py $G $A/pilot_cyc8m03GN/$p $C; [ $? -ne 3 ]; do sleep 600; bash scripts/5_compute/wait_quota.sh $C; done
  echo "$(stamp) $p process-G 8-cycle run ended"; exit 0
fi
[ -f $A/pilot_cyc8m03rN/$p/resources_flexion.json ] && { echo "$(stamp) $p 8-cycle window ended (seen on relaunch)"; exit 0; }
L=$A/pilot_cyc8m03/${p}_gpu$G/case.log
if ! grep -q "N O R M A L" $L 2>/dev/null; then
  grep -q "E R R O R" $L 2>/dev/null && { echo "$(stamp) $p insertion not normal"; exit 0; }
  bash scripts/5_compute/wait_quota.sh $C
  until python scripts/5_compute/h18_run_gpu_case.py $G $A/pilot_cyc8m03/$p $C; [ $? -ne 3 ]; do sleep 600; bash scripts/5_compute/wait_quota.sh $C; done
  grep -q "N O R M A L" $L || { echo "$(stamp) $p insertion not normal"; exit 0; }
fi
if [ -d $A/pilot_cyc8m03rN/$p ]; then
  python3 -c "
import sys; sys.path.insert(0, 'scripts/5_compute'); import h24_preflight
d = '$A/pilot_cyc8m03rN/$p'; h24_preflight.valid(d) or print('$p h24 check', h24_preflight.check(d)['ok'])"
else
  python scripts/5_compute/h47_restart_pilot.py build $A/pilot_cyc8m03rN/$p $A/pilot_cyc8m03/${p}_gpu$G 'window_max_ups=0' || { echo "$(stamp) $p window build failed"; exit 1; }
  if [ -d $A/pilot_cyc8vrN/$p ]; then
    python3 - "$A/pilot_cyc8vrN/$p/w_flexion/restart.feb" "$A/pilot_cyc8m03rN/$p/w_flexion/restart.feb" <<'EOF' || { echo "$(stamp) $p GATE 1 FAIL (window deck differs beyond fric_coeff); not launched"; exit 1; }
import re, sys
m = lambda f: re.sub(r'(<fric_coeff[^>]*>)[0-9.eE+-]+(</fric_coeff>)', r'\1MU\2', open(f).read())
sys.exit(0 if m(sys.argv[1]) == m(sys.argv[2]) else 1)
EOF
    echo "$(stamp) $p gate 1 (window deck vs mu 0.35) PASS"
  fi
fi
for i in $(seq 36); do bash scripts/5_compute/wait_quota.sh $C; python scripts/5_compute/h47_restart_pilot.py run $A/pilot_cyc8m03rN/$p $G $C flexion; [ -f $A/pilot_cyc8m03rN/$p/resources_flexion.json ] && break; sleep 600; done
echo "$(stamp) $p 8-cycle window ended"
