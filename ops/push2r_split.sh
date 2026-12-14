#!/bin/bash
# Split lane for the push2 retry (foreman 11-22 19:1x): ops/push2r_lane.sh <gpu> <cores> <designs> on an idle GPU while the live GPU 0
# retry lane (push2_finish.sh -> push2_retry.sh 0 4 ALL) is on an earlier design. The live lane skips a design once its
# case_first_fail.log exists ("already retried"; the retry copies it first thing), so two lanes never run the same window.
# The live push2_finish.sh writes push2_summary.json + PUSH2 FINISH DONE when its own loop ends, maybe before a split design ends: this
# lane then waits for that marker and re-runs ops/push2_summary.py (same script) if one of its e09 jsons is newer than the summary.
# Markers in its own log: PUSH2 SPLIT <gpu> RUNS DONE (ops/finish_lane.sh push2 waits for it), PUSH2 SPLIT <gpu> DONE.
# usage: push2r_split.sh <gpu> <cores> p094 ...
cd /raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026
G=$1; C=$2; shift 2; L=human_study/al_v2/pilot_push; EV=../biocage-evo; D=$EV/results/method/e09
echo "$(date '+%m-%d %H:%M') split designs: $*"
bash $EV/ops/push2r_lane.sh $G $C "$@" | grep --line-buffered -v 'PUSH2 RETRY'
echo "$(date '+%m-%d %H:%M') PUSH2 SPLIT $G RUNS DONE"
until grep -qs 'PUSH2 FINISH DONE' $L/push2_retry.log; do sleep 300; done
for p in "$@"; do
  if [ $D/${p}_push_post2.json -nt $D/push2_summary.json ]; then
    (cd $EV && python ops/push2_summary.py > results/method/e09/push2_summary.log 2>&1); echo "$(date '+%m-%d %H:%M') push2_summary re-run ($p newer)"; break
  fi
done
echo "$(date '+%m-%d %H:%M') PUSH2 SPLIT $G DONE"
