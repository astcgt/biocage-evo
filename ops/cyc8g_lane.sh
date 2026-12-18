#!/bin/bash
# CYC8G lane (pre-registration results/method/e10/CYC8G_PREREGISTRATION.md, PI pending item 68 b): one process-G 8-cycle run (class pilot_cyc8g56GNdt:
# pilot_cyc8m03GN + window_dt 0.005), h18 single run (insertion + flexion window) on cbuild_fric with BIOCAGE_STICK_MEMORY=1, as the CYC8M03 process-G route.
# Run A = pilot_cyc8g56GNdt/<p> (6 threads), run B = pilot_cyc8g56GNdt/<p>r1 (4 threads); A and B case.feb are compared here before the start.
# ONE start per run, no continuation, no rerun (file attempts). Machine-time cap 72 h (file time_limit_hit). Log: platform
# human_study/al_v2/gap_1208/lane_cyc8g_<p>_<run>.log, "CYC8G LANE DONE" at the end. Built by ops/cyc8g_build.py; read by ops/cyc8g_read.py.
# usage: cyc8g_lane.sh <design> <A|B> <gpu> <cores>
cd /raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026 || exit 1
A=human_study/al_v2; p=$1; R=$2; G=$3; C=$4; T=$p; [ $R = B ] && T=${p}r1; D=$A/pilot_cyc8g56GNdt/$T; W=${D}_gpu$G; CAP=$(( 72 * 3600 )); stamp() { date '+%m-%d %H:%M'; }
exec >> $A/gap_1208/lane_cyc8g_${p}_$R.log 2>&1
if ls ${D}_gpu*/resources.json >/dev/null 2>&1 || [ -f $D/time_limit_hit ]; then echo "$(stamp) $p $R: already ended"; echo "$(stamp) CYC8G LANE DONE"; exit 0; fi
if [ -f $D/attempts ]; then echo "$(stamp) $p $R: one start used, no second start"; echo "$(stamp) CYC8G LANE DONE"; exit 0; fi
cmp -s $A/pilot_cyc8g56GNdt/$p/case.feb $A/pilot_cyc8g56GNdt/${p}r1/case.feb || { echo "$(stamp) $p $R: build gate failed (A and B case.feb differ), not run"; echo "$(stamp) CYC8G LANE DONE"; exit 0; }
while true; do                     # h18 exits 3 (too few idle cores) or 4 (stale preflight that fails) without starting FEBio: wait and try again
  bash scripts/5_compute/wait_quota.sh $C
  BIOCAGE_FEBIO=$PWD/third_party/FEBio/cbuild_fric/bin/febio4 BIOCAGE_STICK_MEMORY=1 python scripts/5_compute/h18_run_gpu_case.py $G $D $C > $D/h18.out 2>&1 & HP=$!
  for i in $(seq 60); do [ -f $W/started_at ] && break; kill -0 $HP 2>/dev/null || break; sleep 5; done
  [ -f $W/started_at ] && break
  wait $HP; echo "$(stamp) $p $R: not started ($(tail -1 $D/h18.out)), waiting"; sleep 300
done
echo 1 > $D/attempts; echo "$(stamp) $p $R ($W) started on GPU $G, $C threads"
( sleep $CAP; [ -f $W/resources.json ] || { date '+%F %T' > $D/time_limit_hit; bash scripts/5_compute/kill_febio.sh $W/w_flexion; bash scripts/5_compute/kill_febio.sh $W; } ) & WP=$!
wait $HP; echo "$(stamp) $p $R ended (h18 exit $?)"
kill $WP 2>/dev/null
echo "$(stamp) CYC8G LANE DONE"
