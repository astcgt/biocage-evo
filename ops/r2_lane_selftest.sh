#!/bin/bash
# Self-test of the insertion time limit of the round-2 friction lane (ops/r2_lane.sh + ops/r2_cap_run.sh; round-2 amendment 2026-12-23b).
# No solver, no GPU, no file of the platform: a throw-away tree with stand-ins of the platform programs (case starter, window builder, quota wait)
# and a stand-in solver (a copy of "sleep" named febio4, so the stop rule meets a process of the real name in a folder of the real layout).
#   r2_lane_selftest.sh                         test the two scripts of this folder
#   r2_lane_selftest.sh <lane.sh> <cap_run.sh>  test other versions (mutation check: the versions before the amendment must FAIL)
# Four cases, limit 4 s:
#   p001  the insertion does not end (no end line in its log; a checkpoint of an earlier step exists)      -> not computable, no window
#   p002  the insertion ends normally after 1 s; then the step runs windows inside the folder that never end -> stays computable, windows built
#   p003  the insertion ends with an error after 1 s (a checkpoint of an earlier step exists)               -> not computable, no window
#   p004  the whole step ends normally after 1 s                                                            -> windows built
# Exit 0 = all checks pass. Prints one line per check and a JSON summary.
HERE="$(dirname "$(readlink -f "$0")")"; LANE=${1:-$HERE/r2_lane.sh}; CAPR=${2:-$HERE/r2_cap_run.sh}
T=$(mktemp -d); E=$T/biocage-evo/ops; P=$T/biocage_simulation_test_oct2026; A=$P/human_study/al_v2
mkdir -p $E $P/scripts/5_compute $A $T/bin $T/other; cp "$LANE" $E/r2_lane.sh; cp "$CAPR" $E/r2_cap_run.sh; cp "$(command -v sleep)" $T/bin/febio4
cat > $P/human_study/current_settings.json <<'J'
{"classes": {"human_study/al_v2/tS/": {"restart_env": {"BIOCAGE_STICK_MEMORY": "1"}},
             "human_study/al_v2/tSrN/": {"restart_env": {"BIOCAGE_STICK_MEMORY": "1"}, "window_drive_mode": "rigid_relative", "window_min_residual": 0.0001, "window_max_ups": 0}}}
J
echo 'exit 0' > $P/scripts/5_compute/wait_quota.sh
cat > $P/scripts/5_compute/h18_run_gpu_case.py <<'PY'
# stand-in of the case starter: <gpu> <case folder> <threads>. Like the real one it starts a second program, which starts the solver and starts the next one when a solver ends.
import os, sys, subprocess, time
T = os.environ['R2_SELFTEST_ROOT']; g, case = sys.argv[1], sys.argv[2]; p = os.path.basename(case); d = f'{case}_gpu{g}'
os.makedirs(d + '/w_extension'); os.makedirs(d + '/w_flexion'); open(d + '/started_at', 'w').write(str(time.time())); open(T + '/calls.log', 'a').write(f'H18 {p}\n')
open(d + '/case.dmp', 'w').write('state at the end of an earlier step'); open(d + '/case.xplt', 'w').write('x'); open(d + '/launched_feb.sha256', 'w').write('x')
log = lambda s: open(d + '/case.log', 'a').write(s)
log(' converged at time : 2.4\n'); time.sleep(1)
if p == 'p003': log(' E R R O R   T E R M I N A T I O N\n'); open(d + '/resources.json', 'w').write('{"exit": 1, "normal": false}'); sys.exit(1)
if p in ('p002', 'p004'): log(' N O R M A L   T E R M I N A T I O N\n')
if p == 'p004': open(d + '/resources.json', 'w').write('{"exit": 0, "normal": false}'); sys.exit(0)      # "normal": false on purpose: the lane must not use this field
runner = ("import os, sys, subprocess\n"
          "open(sys.argv[3], 'a').write(str(os.getpid()) + '\\n')\n"
          "while True:\n"
          "    for w in sys.argv[2].split(','): subprocess.run([sys.argv[1], '1000'], cwd=w)\n")
where = d if p == 'p001' else f'{d}/w_extension,{d}/w_flexion'
subprocess.run([sys.executable, '-c', runner, T + '/bin/febio4', where, T + '/pids'])
PY
cat > $P/scripts/5_compute/h47_restart_pilot.py <<'PY'
# stand-in of the window builder / window starter
import os, sys
T = os.environ['R2_SELFTEST_ROOT']; W = sys.argv[2]; p = os.path.basename(W)
if sys.argv[1] == 'build': os.makedirs(W, exist_ok=True); open(W + '/preflight.json', 'w').write('{}'); open(T + '/calls.log', 'a').write(f'BUILD {p} from {os.path.basename(sys.argv[3])}\n')
else:
    w = sys.argv[5]; s = '' if w == 'extension' else '_' + w; open(f'{W}/started_at{s}', 'w').write('0'); open(f'{W}/resources{s}.json', 'w').write('{"normal": true}'); open(T + '/calls.log', 'a').write(f'RUN {p} {w}\n')
PY
export R2_SELFTEST_ROOT=$T R2_INS_CAP_S=4
( cd $T/other && exec $T/bin/febio4 1000 ) & other=$!                    # a solver of the same name in another folder: must stay alive
t0=$SECONDS; bash $E/r2_lane.sh fric 9 tS p001 p002 p003 p004; rc1=$?; wall=$((SECONDS - t0))
kill -0 $other 2>/dev/null && bystander=1 || bystander=0
left=0; for q in $(pgrep -u "$(id -u)" -x febio4); do case "$(readlink /proc/$q/cwd 2>/dev/null)" in $A/*) left=$((left+1));; esac; done
for q in $(cat $T/pids 2>/dev/null); do kill -0 $q 2>/dev/null && left=$((left+1)); done
cp $T/calls.log $T/calls_1.log
bash $E/r2_lane.sh fric 9 tS p001 p002 p003 p004; rc2=$?                  # second start of the same lane: nothing is run again, p002 keeps its windows
kill $other 2>/dev/null; wait $other 2>/dev/null
L=$A/tS_r2_lanes.log; n1=$(grep -c . $T/calls_1.log); second=$(tail -n +$((n1+1)) $T/calls.log | tr '\n' ';')
fail=0; out=; chk() { if eval "$2"; then r=true; else r=false; fail=1; fi; echo "$1: $r"; out="$out\"$1\": $r, "; }
I=$A/tS
chk lane_exit_0_twice                                    '[ $rc1 -eq 0 ] && [ $rc2 -eq 0 ]'
chk p001_no_normal_end_is_not_computable                 '[ -f $I/p001_gpu9/TIME_CAP_insertion ] && [ ! -f $I/p001_gpu9/LIMIT_after_insertion_end ] && ! grep -q "BUILD p001" $T/calls.log'
chk p002_insertion_ended_normally_stays_computable       '[ -f $I/p002_gpu9/LIMIT_after_insertion_end ] && [ ! -f $I/p002_gpu9/TIME_CAP_insertion ] && grep -q "BUILD p002 from p002_gpu9" $T/calls_1.log && grep -q "RUN p002 extension" $T/calls_1.log && grep -q "RUN p002 flexion" $T/calls_1.log'
chk p003_error_end_with_an_old_checkpoint_gets_no_window '! grep -q "BUILD p003" $T/calls.log && grep -q "p003 no normal end of the insertion" $L'
chk p004_normal_step_gets_its_windows                    'grep -q "BUILD p004" $T/calls_1.log && grep -q "RUN p004 flexion" $T/calls_1.log && [ ! -f $I/p004_gpu9/TIME_CAP_insertion ] && [ ! -f $I/p004_gpu9/LIMIT_after_insertion_end ]'
chk no_solver_and_no_starter_left_after_the_stop         '[ $left -eq 0 ]'
chk solver_in_another_folder_untouched                   '[ $bystander -eq 1 ]'
chk second_lane_start_runs_nothing_again                 '[ -z "$second" ] && [ $(grep -c "interrupted" $L) -eq 0 ]'
chk second_lane_start_keeps_p002_windows                 '[ $(grep -c "p002 extension window status 0" $L) -eq 2 ] && [ $(grep -c "p002 flexion window status 0" $L) -eq 2 ]'
echo "{${out}\"wall_s_first_start\": $wall, \"limit_s\": 4, \"lane\": \"$(basename "$LANE")\", \"PASS\": $([ $fail -eq 0 ] && echo true || echo false)}"
[ -n "$R2_SELFTEST_KEEP" ] && echo "tree kept: $T" || rm -rf $T
exit $fail
