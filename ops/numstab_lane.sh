#!/bin/bash
# NUMSTAB lane (pre-registration results/method/fric/NUMSTAB_PREREGISTRATION.md): same-input replicates of the verdict runs of the pass designs,
# PI 2026-12-14 「如果這個收斂問題是會在合格設計出現，就需要解決並確定數值穩定與正確」.
# build: h47 build of pilot_numstab_r/<p> (windows, keys of pilot_mu03r, from pilot_mu03/<p>_gpu*) for p036 p110 p094 and pilot_numstab_c/<p>
#        (8-cycle window, keys of pilot_cyc8m03rN, from pilot_cyc8m03/<p>_gpu3) for p036 p110. Build gate: every window restart.feb is byte-identical
#        to the production one (pilot_mu03r/<p>/w_<w>, pilot_cyc8m03rN/<p>/w_flexion). No FEBio run.
# run <gpu> <cores> <cap hours> <item> ...   item = <set>/<design>:<window>. ONE start per window (file attempts_<window>), machine-time cap (file
#        time_limit_hit_<window>). Thread count differs from production (6) on purpose: <cores> threads give another summation order.
# Log: platform human_study/al_v2/gap_1208/lane_numstab_<gpu>.log, "NUMSTAB LANE DONE" at the end. Read: python ops/numstab.py read.
cd /raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026 || exit 1
A=human_study/al_v2; stamp() { date '+%m-%d %H:%M'; }
KEYS_R='restart_env={"BIOCAGE_STICK_MEMORY": "1"}'
if [ "$1" = build ]; then
  for p in p036 p110 p094; do D=$A/pilot_numstab_r/$p; src=$(ls -d $A/pilot_mu03/${p}_gpu* | head -1)
    [ -d $D ] || OMP_NUM_THREADS=1 python scripts/5_compute/h47_restart_pilot.py build $D $src "$KEYS_R" window_min_residual=0.0001 'window_drive_mode="rigid_relative"' || echo "$(stamp) $D build failed"
    for w in flexion extension; do cmp -s $D/w_$w/restart.feb $A/pilot_mu03r/$p/w_$w/restart.feb && echo "$(stamp) $D $w build gate ok ($src)" || echo "$(stamp) $D $w build gate FAILED"; done
  done
  for p in p036 p110; do D=$A/pilot_numstab_c/$p; src=$(ls -d $A/pilot_cyc8m03/${p}_gpu* | head -1)
    [ -d $D ] || OMP_NUM_THREADS=1 python scripts/5_compute/h47_restart_pilot.py build $D $src 'window_max_ups=0' || echo "$(stamp) $D build failed"
    cmp -s $D/w_flexion/restart.feb $A/pilot_cyc8m03rN/$p/w_flexion/restart.feb && echo "$(stamp) $D flexion build gate ok ($src)" || echo "$(stamp) $D flexion build gate FAILED"
  done; echo "$(stamp) NUMSTAB BUILD DONE"; exit 0
fi
G=$2; C=$3; CAP=$(( $4 * 3600 )); shift 4; exec >> $A/gap_1208/lane_numstab_$G.log 2>&1
for it in "$@"; do
  c=${it%:*}; w=${it#*:}; D=$A/$c; X=$([ $w = extension ] && echo "" || echo _$w)   # h47 file suffix: none for extension
  if [ -f $D/resources$X.json ] || [ -f $D/time_limit_hit_$w ]; then echo "$(stamp) $c $w: already ended"; continue; fi
  if [ -f $D/attempts_$w ]; then echo "$(stamp) $c $w: one start used, no second start"; continue; fi
  if ! cmp -s $D/w_$w/restart.feb $A/$([ ${c%/*} = pilot_numstab_r ] && echo pilot_mu03r || echo pilot_cyc8m03rN)/${c#*/}/w_$w/restart.feb; then echo "$(stamp) $c $w: build gate failed, not run"; continue; fi
  while true; do                     # h47 exits without starting FEBio when too few cores are idle or the preflight is stale: wait and try again (nothing was run)
    bash scripts/5_compute/wait_quota.sh $C
    python scripts/5_compute/h47_restart_pilot.py run $D $G $C $w > $D/h47_$w.out 2>&1 & HP=$!
    for i in $(seq 60); do [ -f $D/started_at$X ] && break; kill -0 $HP 2>/dev/null || break; sleep 5; done
    [ -f $D/started_at$X ] && break
    wait $HP; echo "$(stamp) $c $w: not started ($(tail -1 $D/h47_$w.out)), waiting"; sleep 300
  done
  echo 1 > $D/attempts_$w; echo "$(stamp) $c $w started on GPU $G, $C threads"
  ( sleep $CAP; [ -f $D/resources$X.json ] || { date '+%F %T' > $D/time_limit_hit_$w; bash scripts/5_compute/kill_febio.sh $D/w_$w; } ) & WP=$!
  wait $HP; echo "$(stamp) $c $w ended (h47 exit $?)"
  kill $WP 2>/dev/null
done
echo "$(stamp) NUMSTAB LANE DONE gpu $G: $*"
