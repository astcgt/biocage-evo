#!/bin/bash
# Self-test of the round-2 lane (ops/r2_lane.sh + ops/r2_cap_run.sh): the insertion time limit (round-2 amendment 2026-12-23b) and the cases that
# never started (amendment 2026-12-23c).
# No solver, no GPU, no file of the platform: a throw-away tree with stand-ins of the platform programs (case starter, window builder, tied builder,
# quota wait) and a stand-in solver (a copy of "sleep" named febio4, so the stop rule meets a process of the real name in a folder of the real layout).
#   r2_lane_selftest.sh                         test the two scripts of this folder
#   r2_lane_selftest.sh <lane.sh> <cap_run.sh>  test other versions (mutation check: an earlier version must FAIL; set R2_SELFTEST_CASES without p006
#                                               for a lane that has no R2_RETRY_N, or it waits 36 times 10 minutes)
# Friction lane, limit 4 s, two lane starts one after the other:
#   p001  the insertion does not end (no end line in its log; a checkpoint of an earlier step exists)        -> not computable, no window
#   p002  the insertion ends normally after 1 s; then the step runs windows inside the folder that never end   -> stays computable, windows built
#   p003  the insertion ends with an error after 1 s (a checkpoint of an earlier step exists)                 -> not computable, no window
#   p004  the whole step ends normally after 1 s                                                              -> windows built
#   p005  first lane start: the case starter makes the run folder and refuses (exit 4, preflight)             -> NOT STARTED, folder removed;
#         second lane start: the step runs normally                                                           -> windows built
#   all   the insertion class of the test names the marker BIOCAGE_WINDOWS_BY_RESTART in restart_env, and the calling shell exports it too:
#         the insertion step must get the other keys of restart_env and NOT the marker (so the platform runner skips the windows inside the folder)
#   p006  the case starter makes the run folder and says "no idle cores" (exit 3) every time                  -> NOT STARTED at both lane starts
# Tied lane, two starts: p007  first start refused (exit 4) -> NOT STARTED; second start: prerun, split build, split run.
# Exit 0 = all checks pass. Prints one line per check and a JSON summary.
HERE="$(dirname "$(readlink -f "$0")")"; LANE=${1:-$HERE/r2_lane.sh}; CAPR=${2:-$HERE/r2_cap_run.sh}; CASES=${R2_SELFTEST_CASES:-p001 p002 p003 p004 p005 p006}
T=$(mktemp -d); E=$T/biocage-evo/ops; P=$T/biocage_simulation_test_oct2026; A=$P/human_study/al_v2
mkdir -p $E $P/scripts/5_compute $A $T/bin $T/other; cp "$LANE" $E/r2_lane.sh; cp "$CAPR" $E/r2_cap_run.sh; cp "$(command -v sleep)" $T/bin/febio4
cat > $P/human_study/current_settings.json <<'J'
{"classes": {"human_study/al_v2/tS/": {"restart_env": {"BIOCAGE_STICK_MEMORY": "1", "BIOCAGE_WINDOWS_BY_RESTART": "1"}},
             "human_study/al_v2/tSrN/": {"restart_env": {"BIOCAGE_STICK_MEMORY": "1"}, "window_drive_mode": "rigid_relative", "window_min_residual": 0.0001, "window_max_ups": 0}}}
J
echo 'exit 0' > $P/scripts/5_compute/wait_quota.sh
cat > $P/scripts/5_compute/h18_run_gpu_case.py <<'PY'
# stand-in of the case starter: <gpu> <case folder> <threads>. Like the real one it makes the run folder and copies the inputs BEFORE its two refusals
# (exit 4 preflight, exit 3 no idle cores), writes started_at just before the solver, and starts a second program, which starts the solver and the next one when a solver ends.
import os, sys, subprocess, time
T = os.environ['R2_SELFTEST_ROOT']; g, case = sys.argv[1], sys.argv[2]; p = os.path.basename(case); st = os.path.basename(os.path.dirname(case)); d = f'{case}_gpu{g}'
os.makedirs(d + '/w_extension', exist_ok=True); os.makedirs(d + '/w_flexion', exist_ok=True)
for f in ('case.feb', 'case.json', 'cage_elems.npz', 'w_extension/restart.feb', 'w_flexion/restart.feb'): open(f'{d}/{f}', 'w').write('copy of an input')
open(f'{T}/env_{st}_{p}.txt', 'w').write(' '.join(sorted(f'{k}={v}' for k, v in os.environ.items() if k.startswith('BIOCAGE_') and k != 'BIOCAGE_FEBIO')))
cf = f'{T}/count_{st}_{p}'; n = int(open(cf).read()) + 1 if os.path.exists(cf) else 1; open(cf, 'w').write(str(n)); open(T + '/calls.log', 'a').write(f'H18 {st} {p}\n')
if p == 'p006': print('only 0 idle cores'); sys.exit(3)
if p in ('p005', 'p007') and st in ('tS', 'tT') and n == 1: print('NOT LAUNCHED: h24 preflight FAIL'); sys.exit(4)
open(d + '/started_at', 'w').write(str(time.time()))
if st in ('tT', 'tT2'): open(d + '/resources.json', 'w').write('{"exit": 0, "normal": true}'); sys.exit(0)
open(d + '/case.dmp', 'w').write('state at the end of an earlier step'); open(d + '/case.xplt', 'w').write('x'); open(d + '/launched_feb.sha256', 'w').write('x')
log = lambda s: open(d + '/case.log', 'a').write(s)
log(' converged at time : 2.4\n'); time.sleep(1)
if p == 'p003': log(' E R R O R   T E R M I N A T I O N\n'); open(d + '/resources.json', 'w').write('{"exit": 1, "normal": false}'); sys.exit(1)
if p in ('p002', 'p004', 'p005'): log(' N O R M A L   T E R M I N A T I O N\n')
if p in ('p004', 'p005'): open(d + '/resources.json', 'w').write('{"exit": 0, "normal": false}'); sys.exit(0)      # "normal": false on purpose: the lane must not use this field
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
cat > $P/scripts/5_compute/h63_new_design_runner.py <<'PY'
# stand-in of the tied split build: refuses when a prerun has no end record (as the real builder does), else makes the split decks
import os, sys, glob
T = os.environ['R2_SELFTEST_ROOT']; A = 'human_study/al_v2'; a = sys.argv; ss = a[a.index('--set') + 1]; ps = a[a.index('--prerun') + 1]
if not glob.glob(f'{A}/{ps}/p007_gpu*/resources.json'): open(T + '/calls.log', 'a').write('SPLITBUILD refused\n'); sys.exit(1)
os.makedirs(f'{A}/{ss}/p007', exist_ok=True); open(f'{A}/{ss}/p007/case.feb', 'w').write('deck'); open(T + '/calls.log', 'a').write('SPLITBUILD p007\n')
PY
export R2_SELFTEST_ROOT=$T R2_INS_CAP_S=4 R2_RETRY_N=2 R2_RETRY_S=0 BIOCAGE_WINDOWS_BY_RESTART=1      # the marker is in the class AND in the calling shell: the insertion step must still not get it
( cd $T/other && exec $T/bin/febio4 1000 ) & other=$!                    # a solver of the same name in another folder: must stay alive
t0=$SECONDS; bash $E/r2_lane.sh fric 9 tS $CASES; rc1=$?; wall=$((SECONDS - t0))
kill -0 $other 2>/dev/null && bystander=1 || bystander=0
left=0; for q in $(pgrep -u "$(id -u)" -x febio4); do case "$(readlink /proc/$q/cwd 2>/dev/null)" in $A/*) left=$((left+1));; esac; done
for q in $(cat $T/pids 2>/dev/null); do kill -0 $q 2>/dev/null && left=$((left+1)); done
[ -d $A/tS/p005_gpu9 ] && f5=1 || f5=0; [ -d $A/tS/p006_gpu9 ] && f6=1 || f6=0
cp $T/calls.log $T/calls_1.log; L=$A/tS_r2_lanes.log; cp $L $T/log_1.log
bash $E/r2_lane.sh fric 9 tS $CASES; rc2=$?                               # second start of the same lane
n1=$(grep -c . $T/calls_1.log); tail -n +$((n1+1)) $T/calls.log > $T/calls_2.log
bash $E/r2_lane.sh tied 9 tT tT2 design.json p007; rt1=$?; [ -d $A/tT/p007_gpu9 ] && f7=1 || f7=0
bash $E/r2_lane.sh tied 9 tT tT2 design.json p007; rt2=$?
kill $other 2>/dev/null; wait $other 2>/dev/null
LT=$A/tT_r2_lanes.log; I=$A/tS
fail=0; out=; chk() { if eval "$2"; then r=true; else r=false; fail=1; fi; echo "$1: $r"; out="$out\"$1\": $r, "; }
in_cases() { case " $CASES " in *" $1 "*) return 0;; esac; return 1; }
chk lane_exit_0_twice                                    '[ $rc1 -eq 0 ] && [ $rc2 -eq 0 ]'
chk p001_no_normal_end_is_not_computable                 '[ -f $I/p001_gpu9/TIME_CAP_insertion ] && [ ! -f $I/p001_gpu9/LIMIT_after_insertion_end ] && ! grep -q "BUILD p001" $T/calls.log'
chk p002_insertion_ended_normally_stays_computable       '[ -f $I/p002_gpu9/LIMIT_after_insertion_end ] && [ ! -f $I/p002_gpu9/TIME_CAP_insertion ] && grep -q "BUILD p002 from p002_gpu9" $T/calls_1.log && grep -q "RUN p002 extension" $T/calls_1.log && grep -q "RUN p002 flexion" $T/calls_1.log'
chk p003_error_end_with_an_old_checkpoint_gets_no_window '! grep -q "BUILD p003" $T/calls.log && grep -q "p003 no normal end of the insertion" $L'
chk p004_normal_step_gets_its_windows                    'grep -q "BUILD p004" $T/calls_1.log && grep -q "RUN p004 flexion" $T/calls_1.log && [ ! -f $I/p004_gpu9/TIME_CAP_insertion ] && [ ! -f $I/p004_gpu9/LIMIT_after_insertion_end ]'
chk p005_refused_start_is_not_started_and_not_an_outcome 'grep -q "p005 NOT STARTED (the preflight failed" $T/log_1.log && [ $f5 -eq 0 ] && ! grep "p005" $L | grep -q "not computable (\|interrupted, NOT rerun" && ! grep -q "BUILD p005" $T/calls_1.log && grep -q "tS p005" $A/tS_r2_not_started.txt'
chk p005_runs_at_the_next_lane_start                     'grep -q "H18 tS p005" $T/calls_2.log && grep -q "BUILD p005 from p005_gpu9" $T/calls_2.log && grep -q "RUN p005 flexion" $T/calls_2.log'
if in_cases p006; then
chk p006_no_idle_cores_is_not_started_at_both_starts     '[ $(grep -c "p006 NOT STARTED (no idle cores after 2 tries)" $L) -eq 2 ] && [ $f6 -eq 0 ] && [ ! -d $I/p006_gpu9 ] && ! grep "p006" $L | grep -q "not computable (\|interrupted, NOT rerun" && [ $(grep -c "H18 tS p006" $T/calls.log) -eq 4 ]'
fi
chk insertion_step_gets_the_class_environment_without_the_skip_marker '[ "$(cat $T/env_tS_p004.txt)" = "BIOCAGE_STICK_MEMORY=1" ]'
chk no_solver_and_no_starter_left_after_the_stop         '[ $left -eq 0 ]'
chk solver_in_another_folder_untouched                   '[ $bystander -eq 1 ]'
chk second_lane_start_runs_no_ended_step_again           '! grep -q "H18 tS p00[1-4]\|BUILD p00[1-4]\|RUN p00[1-4]" $T/calls_2.log && [ $(grep -c "interrupted, NOT rerun" $L) -eq 0 ]'
chk second_lane_start_keeps_p002_windows                 '[ $(grep -c "p002 extension window status 0" $L) -eq 2 ] && [ $(grep -c "p002 flexion window status 0" $L) -eq 2 ]'
chk tied_refused_start_is_not_started_then_runs          '[ $rt1 -eq 1 ] && [ $f7 -eq 0 ] && grep -q "p007 NOT STARTED (the preflight failed" $LT && [ $rt2 -eq 0 ] && [ -f $A/tT/p007_gpu9/resources.json ] && [ -f $A/tT2/p007_gpu9/resources.json ] && [ $(grep -c "interrupted, NOT rerun" $LT) -eq 0 ]'
echo "{${out}\"wall_s_first_start\": $wall, \"limit_s\": 4, \"cases\": \"$CASES\", \"lane\": \"$(basename "$LANE")\", \"PASS\": $([ $fail -eq 0 ] && echo true || echo false)}"
[ -n "$R2_SELFTEST_KEEP" ] && echo "tree kept: $T" || rm -rf $T
exit $fail
