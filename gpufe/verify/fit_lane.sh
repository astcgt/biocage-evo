#!/bin/bash
# Lane for the fit-for-purpose work: runs a list of production decks on gpufe, one after the other, and reads each finished or
# stopped run with the production friction read-out (fit_read.py) and by deck part (fit_path.py).
# It ends by itself and can be left alone: every run has a hard time limit, a marker file and a line in the lane log.
# usage: CUDA_VISIBLE_DEVICES=<n> bash fit_lane.sh <lane folder> <list file>
#   list file, one run per line:  <run name> <case.feb> <time limit s> [key=value solver / runner options ...]
#   a line that starts with # is skipped. A run name that already has a marker or a report is never started again.
#   touch <lane folder>/YIELD   -> no new run is started (the running one finishes): for another work line that needs the threads.
# Card: with CUDA_VISIBLE_DEVICES the lane stays on that card and waits (at most 2 h per run) until it has FIT_MIN_FREE_MIB
#   (default 16000) of free memory. With FIT_CARDS="3 5 4 1 6 0 2" (an order of preference) the lane picks a card before every run
#   (fit_pick_card.sh: the lowest place among the account's work; a card with at most FIT_MAX_UTIL % use and FIT_MIN_FREE_MIB
#   free in three samples, and no GPU job waiting in the shared scheduler). When the wait for a card runs out (FIT_WAIT_S) the
#   lane ends and the names that were not started stay unused.
# After the reads: FIT_EXTRACT=1 stores the nodal displacements of the states from t 2 on (fit_extract.py, U.npz in the run
#   folder); FIT_DROP_XPLT=1 then deletes the plot file of a run whose read-out program ended without error (about 2 GB a run).
set -u
S=$1; LIST=$2; HERE=$(cd "$(dirname "$0")" && pwd); V2=$HERE/../../results/gpufe_verify/v2
export OMP_NUM_THREADS=${FIT_THREADS:-2} MKL_NUM_THREADS=${FIT_THREADS:-2}     # FIT_THREADS=1 for a second lane on the same card
PY=/opt/tljh/user/bin/python3; MINFREE=${FIT_MIN_FREE_MIB:-16000}; MAXUTIL=${FIT_MAX_UTIL:-25}
mkdir -p "$S"; L=$S/lane.log; echo "lane start $(date '+%F %T') card ${FIT_CARDS:+pick from $FIT_CARDS}${FIT_CARDS:-${CUDA_VISIBLE_DEVICES:-unset}} list $LIST" >> "$L"
cd "$HERE" || exit 2
q() { nvidia-smi --query-gpu="$1" --format=csv,noheader,nounits -i "$2" 2>/dev/null | head -n 1 | tr -d ' '; }
while read -r n c lim rest; do
  case "$n" in ''|\#*) continue;; esac
  [ -e "$S/YIELD" ] && { echo "YIELD found: no new run ($n not started)" >> "$L"; break; }
  if [ -e "$S/$n.done" ] || [ -e "$V2/v20_window_$n.json" ]; then echo "$n has a marker or a report, not started again" >> "$L"; continue; fi
  if [ -n "${FIT_CARDS:-}" ]; then
    CARD=$(bash "$HERE/fit_pick_card.sh" "$S") || { echo "$n not started: no card under the rule (use <= $MAXUTIL %, $MINFREE MiB free, empty scheduler queue) or YIELD; lane ends $(date '+%F %T')" >> "$L"; break; }
    export CUDA_VISIBLE_DEVICES=$CARD
  else
    w=0; while :; do
      FREE=$(q memory.free "${CUDA_VISIBLE_DEVICES:-0}")
      [ "${FREE:-0}" -ge "$MINFREE" ] 2>/dev/null && break
      w=$((w + 60)); [ $w -ge 7200 ] && { echo "$n not started: card short of memory for 2 h (${FREE:-unknown} MiB free)" >> "$L"; continue 2; }; sleep 60; done
  fi
  T0=$(date +%s); echo "$n start $(date '+%F %T') card $CUDA_VISIBLE_DEVICES use $(q utilization.gpu "$CUDA_VISIBLE_DEVICES") % free $(q memory.free "$CUDA_VISIBLE_DEVICES") MiB" >> "$L"
  # shellcheck disable=SC2086
  timeout -k 30 $((lim + 300)) $PY v20_window.py "$c" "$lim" "$n" plot=1 $rest > "$S/$n.log" 2>&1 < /dev/null; rc=$?
  echo "$n end   $(date '+%F %T') card $CUDA_VISIBLE_DEVICES use $(q utilization.gpu "$CUDA_VISIBLE_DEVICES") % free $(q memory.free "$CUDA_VISIBLE_DEVICES") MiB; others on the card: $(nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader -i "$CUDA_VISIBLE_DEVICES" 2>/dev/null | tr '\n' ';')" >> "$L"
  r2=-
  if [ -e "$V2/runs/$n/case.xplt" ]; then timeout -k 30 900 $PY fit_read.py "$V2/runs/$n" "$(dirname "$c")" "$n" > "$S/$n.read.log" 2>&1 < /dev/null; r2=$?
    timeout -k 30 300 $PY fit_path.py "$V2/runs/$n" "$(dirname "$c")" "$n" >> "$S/$n.read.log" 2>&1 < /dev/null     # difference by deck part (report only)
    [ "${FIT_EXTRACT:-0}" = 1 ] && timeout -k 30 1200 $PY fit_extract.py "$V2/runs/$n" >> "$S/$n.read.log" 2>&1 < /dev/null
    [ "${FIT_DROP_XPLT:-0}" = 1 ] && [ "$r2" = 0 ] && [ -e "$V2/fit_read_$n.json" ] && rm -f "$V2/runs/$n/case.xplt"
  fi
  echo "exit $rc read $r2 $(date '+%F %T')" > "$S/$n.done"; echo "$n $(cat "$S/$n.done") seconds $(( $(date +%s) - T0 ))" >> "$L"
done < "$LIST"
echo "ALLDONE $(date '+%F %T')" >> "$L"
