#!/bin/bash
# MU03_DT_STEP lane (pre-registration results/method/fric/MU03_DT_STEP_PREREGISTRATION.md): platform pending item 39 (b)(c).
# build: h47 build of pilot_mu03Grdt/p061, p129 (process G, from pilot_mu03G) and pilot_mu03rdt5/p079, p086, p146 (general insertion, from pilot_mu03),
#        window step 0.005; build gate = every window restart.feb has 100 steps of 0.005. No FEBio run.
# run <gpu> [cores=2]: the 8 windows in the registered order, ONE run each (file attempts_<window>), machine-time limit 3 h (file time_limit_hit_<window>),
#        then ops/pilot_window_read.py on the window and on its production-step base window, then ops/mu03_dt_step_summary.py.
# Log: platform human_study/al_v2/gap_1208/lane_dtstep.log, "MU03_DT_STEP LANE DONE" at the end.
cd /raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026 || exit 1
A=human_study/al_v2; E=../biocage-evo; stamp() { date '+%m-%d %H:%M'; }
ORDER="pilot_mu03Grdt/p061:extension pilot_mu03Grdt/p129:extension pilot_mu03rdt5/p079:extension pilot_mu03rdt5/p079:flexion pilot_mu03rdt5/p086:flexion pilot_mu03rdt5/p086:extension pilot_mu03rdt5/p146:flexion pilot_mu03rdt5/p146:extension"
KEYS_R='restart_env={"BIOCAGE_STICK_MEMORY": "1"}'
if [ "$1" = build ]; then
  for c in pilot_mu03Grdt/p061 pilot_mu03Grdt/p129 pilot_mu03rdt5/p079 pilot_mu03rdt5/p086 pilot_mu03rdt5/p146; do
    s=${c%/*}; p=${c#*/}; D=$A/$c
    if [ $s = pilot_mu03Grdt ]; then src=$(ls -d $A/pilot_mu03G/${p}_gpu* | head -1)
      [ -d $D ] || OMP_NUM_THREADS=1 python scripts/5_compute/h47_restart_pilot.py build $D $src 'window_drive_mode="rigid_relative"' 'window_dt=0.005' || echo "$(stamp) $c build failed"
    else src=$(ls -d $A/pilot_mu03/${p}_gpu* | head -1)
      [ -d $D ] || OMP_NUM_THREADS=1 python scripts/5_compute/h47_restart_pilot.py build $D $src "$KEYS_R" window_min_residual=0.0001 'window_drive_mode="rigid_relative"' 'window_dt=0.005' || echo "$(stamp) $c build failed"
    fi
    for w in $D/w_*; do grep -q '<time_steps>100</time_steps><step_size>0.005</step_size>' $w/restart.feb 2>/dev/null && echo "$(stamp) $c ${w##*/} build gate ok ($src)" || echo "$(stamp) $c ${w##*/} build gate FAILED"; done
  done; echo "$(stamp) MU03_DT_STEP BUILD DONE"; exit 0
fi
G=$2; C=${3:-2}; O=$E/results/method/fric/mu03_dt_step; mkdir -p $O; exec >> $A/gap_1208/lane_dtstep.log 2>&1
for it in $ORDER; do
  c=${it%:*}; w=${it#*:}; s=${c%/*}; p=${c#*/}; D=$A/$c; X=$([ $w = extension ] && echo "" || echo _$w)   # h47 file suffix: none for extension
  if [ ! -f $D/resources$X.json ] && [ ! -f $D/time_limit_hit_$w ]; then
    if [ -f $D/attempts_$w ]; then echo "$(stamp) $c $w: one start used, no second start"
    elif ! python3 -c "import sys; sys.path.insert(0, 'scripts/5_compute'); import h24_preflight as h; sys.exit(0 if h.valid('$D') else 1)"; then echo "$(stamp) $c $w: preflight not valid, not run"
    elif ! grep -q '<time_steps>100</time_steps><step_size>0.005</step_size>' $D/w_$w/restart.feb; then echo "$(stamp) $c $w: build gate failed, not run"
    else
      while true; do                     # h47 exits without starting FEBio when too few cores are idle: wait and try again (nothing was run)
        bash scripts/5_compute/wait_quota.sh $C
        python scripts/5_compute/h47_restart_pilot.py run $D $G $C $w > $D/h47_$w.out 2>&1 & HP=$!
        for i in $(seq 60); do [ -f $D/started_at$X ] && break; kill -0 $HP 2>/dev/null || break; sleep 5; done
        [ -f $D/started_at$X ] && break
        wait $HP; echo "$(stamp) $c $w: not started ($(tail -1 $D/h47_$w.out)), waiting"; sleep 300
      done
      echo 1 > $D/attempts_$w; echo "$(stamp) $c $w started on GPU $G"   # one start: from here on the window is never started again
      ( sleep 10800; [ -f $D/resources$X.json ] || { date '+%F %T' > $D/time_limit_hit_$w; bash scripts/5_compute/kill_febio.sh $D/w_$w; } ) & WP=$!
      wait $HP; echo "$(stamp) $c $w ended (h47 exit $?)"
      kill $WP 2>/dev/null
    fi
  fi
  base=$([ $s = pilot_mu03Grdt ] && echo pilot_mu03Gr || echo pilot_mu03r)
  [ -f $D/w_$w/case.log ] && (cd $E && python ops/pilot_window_read.py ../biocage_simulation_test_oct2026/$D/w_$w $w results/method/fric/mu03_dt_step/${p}_${w}_read.json > /dev/null; echo "$(stamp) $p $w read exit $?")
  (cd $E && python ops/pilot_window_read.py ../biocage_simulation_test_oct2026/$A/$base/$p/w_$w $w results/method/fric/mu03_dt_step/${p}_${w}_base_read.json > /dev/null; echo "$(stamp) $p $w base read exit $?")
done
(cd $E && python ops/mu03_dt_step_summary.py; echo "$(stamp) summary exit $?")
echo "$(stamp) MU03_DT_STEP LANE DONE gpu $G"
