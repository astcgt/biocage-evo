#!/bin/bash
# Lane of the V2a registration. Per design: copy of the production deck with more log records (v02a_state_forces.py deck), FEBio on
# the CPU up to the first record after t 2 (then FEBio is stopped), the comparison on the GPU, at the end the read-out.
# The GPU steps go through regrun.sh (one run per name). FEBio waits for free cores (wait_quota.sh of the platform repository).
# usage: v02a_lane.sh <registration.md> <prefix> <marker directory> <threads> <platform repository> <name>=<source case.feb> [...]
# Before the call: register the placeholder of this tmux session in the account scheduler (see the registration); export CUDA_VISIBLE_DEVICES.
set -u
export MKL_NUM_THREADS=2 CUBLAS_WORKSPACE_CONFIG=:4096:8
ROOT=$(cd "$(dirname "$0")/../.." && pwd); G=$ROOT/gpufe/verify/regrun.sh; PY=/opt/tljh/user/bin/python3
R=$1; PRE=$2; S=$3; TH=$4; P=$5; shift 5; TAGS=""
for nd in "$@"; do n=${nd%%=*}; src=${nd#*=}; T=${PRE}_$n; D=$ROOT/results/gpufe_verify/v2/runs/v02a_$T; TAGS="$TAGS $T"
  [ -e "$D/started_at" ] && { echo "REFUSED: $T was started before" >> $S/lane_$PRE.log; continue; }
  $PY $ROOT/gpufe/verify/v02a_state_forces.py deck "$src" "$D" > $S/lane_${T}_deck.out 2>&1 || { echo "$T deck failed" >> $S/lane_$PRE.log; continue; }
  ( cd "$D" || exit 2
    bash $P/scripts/5_compute/wait_quota.sh $TH || exit 3
    date '+%F %T' > started_at
    OMP_NUM_THREADS=$TH OMP_STACKSIZE=1G BIOCAGE_STICK_MEMORY=1 LD_LIBRARY_PATH=$P/third_party/mkl/lib:${LD_LIBRARY_PATH:-} \
      timeout 2700 prlimit --stack=unlimited $P/third_party/FEBio/cbuild_fric/bin/febio4 -i case.feb -o case.log -silent > stdout.log 2>&1 &
    FP=$!
    while kill -0 $FP 2>/dev/null; do                                  # stop FEBio at the first record after t 2 (states up to t 2 are then complete)
      sleep 20; last=$(grep -a '^\*Time' v2a_s.txt 2>/dev/null | tail -n 1 | awk -F= '{print $2+0}')
      if [ -n "$last" ] && awk "BEGIN{exit !($last > 2.0)}"; then kill -TERM $FP 2>/dev/null; break; fi
    done; wait $FP 2>/dev/null; date '+%F %T' > stopped_at )
  echo "$T febio $(cat $D/started_at 2>/dev/null) -> $(cat $D/stopped_at 2>/dev/null)" >> $S/lane_$PRE.log
  while [ -n "${V02A_WAIT_FILE:-}" ] && ! grep -q ALLDONE "$V02A_WAIT_FILE" 2>/dev/null; do sleep 30; done   # optional: another GPU job of this work line must end first
  OMP_NUM_THREADS=2 bash $G $R v02a_$T v02a_state_forces.py compare "$D" $T near=1.0,1.5,2.0 control=all > $S/lane_$T.out 2>&1; echo done > $S/lane_$T.done
done
OMP_NUM_THREADS=2 bash $G $R v02a_${PRE}_read v02a_read.py $PRE $TAGS > $S/lane_${PRE}_read.out 2>&1
echo done > $S/lane_$PRE.alldone
