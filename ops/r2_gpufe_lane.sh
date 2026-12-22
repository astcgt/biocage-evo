#!/bin/bash
# Round-2 lane for gpufe (GPU Newton + cuDSS, this repository's gpufe/): the SAME window deck that FEBio + cuDSS runs, solved from t 0, and
# its output laid out as a case dir that the same read-out program reads (ops/r2_eval.py; PI 2026-12-23).
# Restriction R04 holds: a gpufe result is for the I/O check and for screening studies; it ranks nothing and gives no verdict.
# Limits of this hook-up (known, not handled here): tied decks of new designs diverge on gpufe with shipped settings (verification items V5 / V6),
# so this lane is for friction windows; gpufe has no checkpoint reader, so every run starts at t 0.
#
#   r2_gpufe_lane.sh <gpu> <batch> <window case dir (platform path)>:<window> [...]
#       per item: gpufe/verify/v20_window.py <dir>/w_<window>/case.feb <budget> r2_<batch>_<case>_<window> plot=1   (budget R2_GPUFE_BUDGET_S, default 3600)
#                 -> results/gpufe_verify/v2/runs/<tag>/ and v20_window_<tag>.json (the runner's own places)
#                 ops/r2_eval.py gpufe-case -> work/round2/<batch>/gpufe_cases/<case>/w_<window>;  ops/r2_eval.py read --backend gpufe
#       One start per item: a tag with a start record is not run again. gpufe uses 2 CPU threads (solver default); the start waits in the
#       platform's wait_quota.sh. Log: work/round2/<batch>/gpufe_lane.log   last line: R2 GPUFE LANE DONE ...
EVO="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"; PLAT="$EVO/../biocage_simulation_test_oct2026"
G=$1; B=$2; shift 2; T=2; BUDGET=${R2_GPUFE_BUDGET_S:-3600}; PY=/opt/tljh/user/bin/python3
L="$EVO/work/round2/$B"; mkdir -p "$L/gpufe_cases" "$L/markers"; exec >> "$L/gpufe_lane.log" 2>&1
stamp() { date '+%m-%d %H:%M:%S'; }
echo "$(stamp) R2 GPUFE LANE START gpu $G batch $B items $*"
for it in "$@"; do
  W=${it%%:*}; w=${it##*:}; p=$(basename "$W"); tag=r2_${B}_${p}_${w}; M="$L/markers/gpufe_${p}_${w}"
  case "$W" in /*) ;; *) W="$PLAT/$W" ;; esac
  deck="$W/w_$w/case.feb"
  [ -f "$deck" ] || { echo "$(stamp) $p $w: no deck $deck: skipped"; continue; }
  if [ -f "$M.started" ] && [ ! -f "$M.ended" ]; then echo "$(stamp) $p $w was started and has no end record: interrupted, NOT rerun"; continue; fi
  if [ ! -f "$M.ended" ]; then
    bash "$PLAT/scripts/5_compute/wait_quota.sh" 0      # 0: the lane's own 2 threads are already in the count through its gpufe_<session> placeholder (ops/r2_start.sh)
    { date '+%F %T'; echo "evo HEAD $(git -C "$EVO" rev-parse --short HEAD) (the gpufe files below may differ from it: hashes of the files as run)"; sha256sum "$EVO"/gpufe/*.py "$EVO"/gpufe/verify/v20_window.py "$deck"; } > "$M.started"
    t0=$(date +%s); echo "$(stamp) $p $w gpufe start on GPU $G (tag $tag)"
    ( cd "$EVO/gpufe/verify" && CUDA_VISIBLE_DEVICES=$G OMP_NUM_THREADS=$T MKL_NUM_THREADS=$T $PY v20_window.py "$deck" $BUDGET $tag plot=1 ) > "$L/gpufe_${p}_${w}.out" 2>&1; rc=$?
    echo "exit $rc wall_s $(( $(date +%s) - t0 )) $(date '+%F %T')" > "$M.ended"; echo "$(stamp) $p $w gpufe ended: $(cat "$M.ended"); $(tail -n 1 "$L/gpufe_${p}_${w}.out" | cut -c1-200)"
  fi
  t1=$(date +%s)
  $PY "$EVO/ops/r2_eval.py" gpufe-case "$W/w_$w" $tag "$L/gpufe_cases/$p/w_$w" && \
  $PY "$EVO/ops/r2_eval.py" read "$L/gpufe_cases/$p/w_$w" --backend gpufe --case $p --window $w --batch $B --solver-record "$EVO/results/gpufe_verify/v2/v20_window_$tag.json" | tr -d '\n' | cut -c1-600
  echo; echo "$(stamp) $p $w gpufe read-out done in $(( $(date +%s) - t1 )) s"
done
echo "$(stamp) R2 GPUFE LANE DONE gpu $G batch $B: $*"; touch "$L/markers/gpufe_lane_gpu${G}.done"
