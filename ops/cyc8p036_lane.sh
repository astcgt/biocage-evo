#!/bin/bash
# CYC8P036 lane (pre-registration results/method/e10/CYC8P036_PREREGISTRATION.md): one small-step 8-cycle run of p036 (window step 0.005, the CYC8DT
# method) from the production checkpoint pilot_cyc8m03/p036_gpu3. Run A = platform pilot_cyc8m03rNdt/p036 (6 threads), run B = pilot_cyc8m03rNdt/p036r1
# (4 threads); both built with h47 build ... window_max_ups=0 window_dt=0.005 and byte-identical inputs (checked here before the start).
# ONE start per run, no continuation, no rerun. Machine-time cap 72 h (file time_limit_hit_flexion). Log: platform human_study/al_v2/gap_1208/lane_cyc8p036_<run>.log,
# "CYC8P036 LANE DONE" at the end. Read: python3 ops/cyc8p036_read.py.   usage: cyc8p036_lane.sh <A|B> <gpu> <cores>
cd /raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026 || exit 1
A=human_study/al_v2; R=$1; G=$2; C=$3; D=$A/pilot_cyc8m03rNdt/p036; [ $R = B ] && D=$A/pilot_cyc8m03rNdt/p036r1; CAP=$(( 72 * 3600 )); stamp() { date '+%m-%d %H:%M'; }
exec >> $A/gap_1208/lane_cyc8p036_$R.log 2>&1
if [ -f $D/resources_flexion.json ] || [ -f $D/time_limit_hit_flexion ]; then echo "$(stamp) $R: already ended"; echo "$(stamp) CYC8P036 LANE DONE"; exit 0; fi
if [ -f $D/attempts_flexion ]; then echo "$(stamp) $R: one start used, no second start"; echo "$(stamp) CYC8P036 LANE DONE"; exit 0; fi
for f in w_flexion/restart.feb case.dmp w_flexion/case.feb w_flexion/window_drive.json; do
  cmp -s $A/pilot_cyc8m03rNdt/p036/$f $A/pilot_cyc8m03rNdt/p036r1/$f || { echo "$(stamp) $R: build gate failed ($f differs between A and B), not run"; echo "$(stamp) CYC8P036 LANE DONE"; exit 0; }
done
while true; do                     # h47 exits without starting FEBio when too few cores are idle or the preflight is stale: wait and try again (nothing was run)
  bash scripts/5_compute/wait_quota.sh $C
  python scripts/5_compute/h47_restart_pilot.py run $D $G $C flexion > $D/h47_flexion.out 2>&1 & HP=$!
  for i in $(seq 60); do [ -f $D/started_at_flexion ] && break; kill -0 $HP 2>/dev/null || break; sleep 5; done
  [ -f $D/started_at_flexion ] && break
  wait $HP; echo "$(stamp) $R: not started ($(tail -1 $D/h47_flexion.out)), waiting"; sleep 300
done
echo 1 > $D/attempts_flexion; echo "$(stamp) $R ($D) started on GPU $G, $C threads"
( sleep $CAP; [ -f $D/resources_flexion.json ] || { date '+%F %T' > $D/time_limit_hit_flexion; bash scripts/5_compute/kill_febio.sh $D/w_flexion; } ) & WP=$!
wait $HP; echo "$(stamp) $R ended (h47 exit $?)"
kill $WP 2>/dev/null
echo "$(stamp) CYC8P036 LANE DONE"
