#!/bin/bash
# Lane of the V2b registration: per design and window one run of v02b_contact_resultant.py (the gpufe contact laws on FEBio's own
# states), one control run on a development window, then the read-out. Every step goes through regrun.sh (one run per name).
# usage: v02b_lane.sh <registration.md> <prefix> <tied window set directory> <marker directory> <control design dir> <control window> <design dir> [...]
# registered call: prefix v2b, control p131_gpu6 extension (GPU: export CUDA_VISIBLE_DEVICES first)
# second registration: export V02B_UNITS=<facts tag> first; the read-out then judges the fixed unit list of v02b_facts_<facts tag>.json
set -u
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 CUBLAS_WORKSPACE_CONFIG=:4096:8
ROOT=$(cd "$(dirname "$0")/../.." && pwd); G=$ROOT/gpufe/verify/regrun.sh
R=$1; PRE=$2; A=$3; S=$4; CD=$5; CW=$6; shift 6; NAMES=""; CT=${PRE}_ctl_${CD%%_*}_$CW
bash $G $R $CT v02b_contact_resultant.py $A/$CD $CW $CT > $S/lane_$CT.out 2>&1
for dd in "$@"; do d=${dd%%_*}; NAMES="$NAMES $d"
  for w in flexion extension; do T=${PRE}_${d}_$w
    bash $G $R $T v02b_contact_resultant.py $A/$dd $w $T > $S/lane_$T.out 2>&1; echo done > $S/lane_$T.done
  done
done
bash $G $R ${PRE}_read v02b_read.py $PRE $CT ${V02B_UNITS:+units=$V02B_UNITS} $NAMES > $S/lane_${PRE}_read.out 2>&1
echo done > $S/lane_$PRE.alldone
