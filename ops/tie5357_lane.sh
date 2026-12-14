#!/bin/bash
# TIE5357 lane (pre-registration results/method/fric/TIE5357_PREREGISTRATION.md): platform pending items 53 and 57, tied configuration.
# build: h14 on the params files (pilot_tie53c: tied_cov_split params with physio_split false, physio_windows ["flexion"]; pilot_tie57: penalty 20.0),
#        h24, then the build gates of ops/tie5357.py. No FEBio run.
# run <gpu>: h18 on each built case in order, 4 cores behind wait_quota.sh. ONE run per case: a case with a claims marker is never started again
#        (an interrupted run is recorded as not computable, not rerun). Log: platform human_study/al_v2/pilot_tie53c/lane.log, "TIE5357 LANE DONE" at the end.
cd /raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026 || exit 1
A=human_study/al_v2; E=../biocage-evo; C=4; stamp() { date '+%m-%d %H:%M'; }
CASES="pilot_tie53c/p000 pilot_tie53c/p131 pilot_tie57/p000"
if [ "$1" = build ]; then
  for c in $CASES; do
    s=${c%/*}; p=${c#*/}
    [ -f $A/$c/case.feb ] && { echo "$(stamp) $c already built"; continue; }
    mkdir -p $A/$s
    python3 - $A/tied_cov_split/${p}_params.json $A/$s/${p}_params.json $s <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
if sys.argv[3] == 'pilot_tie53c': d['physio_split'] = False; d['physio_windows'] = ['flexion']
elif sys.argv[3] == 'pilot_tie57': d['penalty'] = 20.0
json.dump(d, open(sys.argv[2], 'w'), indent=1)
PY
    OMP_NUM_THREADS=1 python3 scripts/3_cage_case/h14_build_case.py $A/$s/${p}_params.json $A/$c > $A/$s/build_$p.log 2>&1 || { echo "$(stamp) $c h14 FAILED"; continue; }
    OMP_NUM_THREADS=1 python3 -c "import sys; sys.path.insert(0, 'scripts/5_compute'); import h24_preflight as h; r = h.check('$A/$c'); print('h24', 'OK' if r['ok'] else 'FAIL', r['errors'])"
  done
  (cd $E && python3 ops/tie5357.py gate53 p000; python3 ops/tie5357.py gate53 p131; python3 ops/tie5357.py gate57)
  echo "$(stamp) TIE5357 BUILD DONE"; exit 0
fi
G=$2; exec >> $A/pilot_tie53c/lane.log 2>&1; mkdir -p $A/pilot_tie53c/claims
for c in $CASES; do
  s=${c%/*}; p=${c#*/}; k=$A/pilot_tie53c/claims/${s}_$p
  [ -d $k ] && { echo "$(stamp) $c already claimed: not started again"; continue; }
  if [ $s = pilot_tie57 ]; then (cd $E && python3 ops/tie5357.py gate57) || { echo "$(stamp) $c build gate FAILED: not run"; mkdir $k; continue; }
  else (cd $E && python3 ops/tie5357.py gate53 $p) || { echo "$(stamp) $c build gate FAILED: not run"; mkdir $k; continue; }; fi
  bash scripts/5_compute/wait_quota.sh $C; mkdir $k; echo "$(stamp) $c start on GPU $G"
  until python scripts/5_compute/h18_run_gpu_case.py $G $A/$c $C; rc=$?; [ $rc -ne 3 ]; do sleep 300; bash scripts/5_compute/wait_quota.sh $C; done
  echo "$(stamp) $c ended (h18 exit $rc): $(tr -d '\n ' < $(ls $A/${c}_gpu*/resources.json 2>/dev/null | head -1) 2>/dev/null | cut -c1-160)"
done
echo "$(stamp) TIE5357 LANE DONE gpu $G"
