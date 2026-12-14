#!/bin/bash
# Retarget round TIEDCOV2 (pre-registration results/method/slipout/TIEDCOV2_PREREGISTRATION.md); copy of ops/tiedcov_lane.sh with the set tied_cov_split_b. One lane = one GPU and a list of designs, in order.
# Per design: h18 on the built case of the platform set human_study/al_v2/tied_cov_split_b (insertion, then the six independent windows), 4 cores, h24 inside h18.
# ONE run per design: a lane claims a design with an atomic mkdir (claims/<design>); a claimed design is never taken again, by this lane or another
# (so two lanes may hold overlapping lists, for example the same list in opposite order). A claimed design without resources.json was interrupted: NOT rerun.
# usage: tiedcov2_lane.sh <lane name> <gpu> <design> [<design> ...]     log: platform human_study/al_v2/tied_cov_split_b/lane_<lane name>.log
cd /raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026 || exit 1
N=$1; G=$2; shift 2; S=human_study/al_v2/tied_cov_split_b; C=4
mkdir -p $S/claims; exec >> $S/lane_$N.log 2>&1
stamp() { date '+%m-%d %H:%M'; }
for p in "$@"; do
  [ -d $S/claims/$p ] && continue
  [ -f $S/$p/case.feb ] || { echo "$(stamp) $p has no built case: skipped"; continue; }
  bash scripts/5_compute/wait_quota.sh $C
  mkdir $S/claims/$p 2>/dev/null || continue                 # another lane took it while this one waited for cores
  echo "$N gpu $G $(stamp)" > $S/claims/$p/lane; echo "$(stamp) $p start on GPU $G"
  until python scripts/5_compute/h18_run_gpu_case.py $G $S/$p $C; rc=$?; [ $rc -ne 3 ]; do sleep 300; bash scripts/5_compute/wait_quota.sh $C; done
  echo "$(stamp) $p ended (h18 exit $rc): $(tr -d '\n ' < $(ls $S/${p}_gpu*/resources.json 2>/dev/null | head -1) 2>/dev/null | cut -c1-160)"
done
echo "$(stamp) LANE DONE $N gpu $G: $*"
