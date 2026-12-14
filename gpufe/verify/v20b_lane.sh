#!/bin/bash
# Lane of the second V20 registration: per design and window one gpufe run of the FEBio restart window (frozen configuration), the verdict
# programs on both codes, then the read-out. Every step goes through regrun.sh (one run per name). No pre-run gate step: the FEBio-only
# facts are listed in the registration, and v20b_read.py is the only judge.
# usage: v20b_lane.sh <registration.md> <prefix> <refprefix> <tied window set directory> <marker directory> <design dir> [<design dir> ...]
# registered call: prefix v20b, refprefix hold, designs p039_gpu3 p046_gpu5 p121_gpu6 p131_gpu6 p137_gpu6 (GPU: export CUDA_VISIBLE_DEVICES first)
set -u
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 CUBLAS_WORKSPACE_CONFIG=:4096:8
ROOT=$(cd "$(dirname "$0")/../.." && pwd); G=$ROOT/gpufe/verify/regrun.sh; O=$ROOT/results/gpufe_verify/v2
R=$1; PRE=$2; REF=$3; A=$4; S=$5; shift 5; NAMES=""
for dd in "$@"; do d=${dd%%_*}; NAMES="$NAMES $d"
  for w in flexion extension; do T=${PRE}_${d}_$w; D=$A/$dd/w_$w
    bash $G $R $T v20_window.py $D/case.feb 3000 $T plot=1 deterministic=true 'auto_penalty_modulus="febio"' 'retie_at="restart"' > $S/lane_$T.out 2>&1
    bash $G $R ${PRE}e_${d}_$w v19_plot.py gpufe $O/runs/$T $D $T sametime > $S/lane_e_$T.out 2>&1
    echo done > $S/lane_$T.done
  done
done
bash $G $R ${PRE}_read v20b_read.py $PRE $REF $NAMES > $S/lane_${PRE}_read.out 2>&1
echo done > $S/lane_$PRE.alldone
