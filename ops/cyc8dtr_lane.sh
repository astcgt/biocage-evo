#!/bin/bash
# CYC8DTR lane (pre-registration results/method/e10/CYC8DTR_PREREGISTRATION.md): one same-input replicate of the CYC8DT small-step 8-cycle run
# of p094 (platform pilot_cyc8m03rNdt/p094r1, built 2026-12-14 with h47 build from pilot_cyc8m03/p094_gpu6, keys window_max_ups=0 window_dt=0.005;
# every input file byte-identical to pilot_cyc8m03rNdt/p094). Thread count 4 (CYC8DT used 6) on purpose: another summation order.
# ONE start, no continuation, no rerun. Machine-time cap 72 h (file time_limit_hit_flexion). Log: platform human_study/al_v2/gap_1208/lane_cyc8dtr.log,
# "CYC8DTR LANE DONE" at the end. Read: python ops/cyc8dtr_read.py.   usage: cyc8dtr_lane.sh <gpu> <cores>
cd /raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026 || exit 1
A=human_study/al_v2; D=$A/pilot_cyc8m03rNdt/p094r1; G=$1; C=$2; CAP=$(( 72 * 3600 )); stamp() { date '+%m-%d %H:%M'; }
exec >> $A/gap_1208/lane_cyc8dtr.log 2>&1
if [ -f $D/resources_flexion.json ] || [ -f $D/time_limit_hit_flexion ]; then echo "$(stamp) p094r1: already ended"; echo "$(stamp) CYC8DTR LANE DONE"; exit 0; fi
if [ -f $D/attempts_flexion ]; then echo "$(stamp) p094r1: one start used, no second start"; echo "$(stamp) CYC8DTR LANE DONE"; exit 0; fi
for f in w_flexion/restart.feb case.dmp w_flexion/case.feb w_flexion/window_drive.json; do
  cmp -s $D/$f $A/pilot_cyc8m03rNdt/p094/$f || { echo "$(stamp) p094r1: build gate failed ($f differs), not run"; echo "$(stamp) CYC8DTR LANE DONE"; exit 0; }
done
while true; do                     # h47 exits without starting FEBio when too few cores are idle or the preflight is stale: wait and try again (nothing was run)
  bash scripts/5_compute/wait_quota.sh $C
  python scripts/5_compute/h47_restart_pilot.py run $D $G $C flexion > $D/h47_flexion.out 2>&1 & HP=$!
  for i in $(seq 60); do [ -f $D/started_at_flexion ] && break; kill -0 $HP 2>/dev/null || break; sleep 5; done
  [ -f $D/started_at_flexion ] && break
  wait $HP; echo "$(stamp) p094r1: not started ($(tail -1 $D/h47_flexion.out)), waiting"; sleep 300
done
echo 1 > $D/attempts_flexion; echo "$(stamp) p094r1 started on GPU $G, $C threads"
( sleep $CAP; [ -f $D/resources_flexion.json ] || { date '+%F %T' > $D/time_limit_hit_flexion; bash scripts/5_compute/kill_febio.sh $D/w_flexion; } ) & WP=$!
wait $HP; echo "$(stamp) p094r1 ended (h47 exit $?)"
kill $WP 2>/dev/null
echo "$(stamp) CYC8DTR LANE DONE"
