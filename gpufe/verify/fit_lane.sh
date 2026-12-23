#!/bin/bash
# Development lane for the fit-for-purpose work (no registration, no verdict): runs a list of production decks on gpufe,
# one after the other, and reads each finished or stopped run with the production friction read-out (fit_read.py) and by
# deck part (fit_path.py).
# It ends by itself and can be left alone: every run has a hard time limit, a marker file and a line in the lane log.
# usage: CUDA_VISIBLE_DEVICES=<n> bash fit_lane.sh <lane folder> <list file>
#   list file, one run per line:  <run name> <case.feb> <time limit s> [key=value solver / runner options ...]
#   a line that starts with # is skipped. A run name that already has a marker or a report is never started again.
#   touch <lane folder>/YIELD   -> no new run is started (the running one finishes): for another work line that needs the threads.
# Before each start the lane waits (at most 2 h) until the card has FIT_MIN_FREE_MIB (default 16000) of free memory.
set -u
S=$1; LIST=$2; HERE=$(cd "$(dirname "$0")" && pwd); V2=$HERE/../../results/gpufe_verify/v2
export OMP_NUM_THREADS=${FIT_THREADS:-2} MKL_NUM_THREADS=${FIT_THREADS:-2}     # FIT_THREADS=1 for a second lane on the same card
mkdir -p "$S"; L=$S/lane.log; echo "lane start $(date '+%F %T') card ${CUDA_VISIBLE_DEVICES:-unset} list $LIST" >> "$L"
cd "$HERE" || exit 2
while read -r n c lim rest; do
  case "$n" in ''|\#*) continue;; esac
  [ -e "$S/YIELD" ] && { echo "YIELD found: no new run ($n not started)" >> "$L"; break; }
  if [ -e "$S/$n.done" ] || [ -e "$V2/v20_window_$n.json" ]; then echo "$n has a marker or a report, not started again" >> "$L"; continue; fi
  w=0; while :; do
    FREE=$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i "${CUDA_VISIBLE_DEVICES:-0}" 2>/dev/null | head -n 1 | tr -d ' ')
    [ "${FREE:-0}" -ge "${FIT_MIN_FREE_MIB:-16000}" ] 2>/dev/null && break
    w=$((w + 60)); [ $w -ge 7200 ] && { echo "$n not started: card short of memory for 2 h (${FREE:-unknown} MiB free)" >> "$L"; continue 2; }; sleep 60; done
  T0=$(date +%s)
  # shellcheck disable=SC2086
  timeout -k 30 $((lim + 300)) /opt/tljh/user/bin/python3 v20_window.py "$c" "$lim" "$n" plot=1 $rest > "$S/$n.log" 2>&1 < /dev/null; rc=$?
  r2=-
  if [ -e "$V2/runs/$n/case.xplt" ]; then timeout -k 30 900 /opt/tljh/user/bin/python3 fit_read.py "$V2/runs/$n" "$(dirname "$c")" "$n" > "$S/$n.read.log" 2>&1 < /dev/null; r2=$?
    timeout -k 30 300 /opt/tljh/user/bin/python3 fit_path.py "$V2/runs/$n" "$(dirname "$c")" "$n" >> "$S/$n.read.log" 2>&1 < /dev/null; fi     # difference by deck part (report only)
  echo "exit $rc read $r2 $(date '+%F %T')" > "$S/$n.done"; echo "$n $(cat "$S/$n.done") seconds $(( $(date +%s) - T0 ))" >> "$L"
done < "$LIST"
echo "ALLDONE $(date '+%F %T')" >> "$L"
