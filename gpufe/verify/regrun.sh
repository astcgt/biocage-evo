#!/bin/bash
# Wrapper for ONE registered run of a gpufe verification script. It refuses to start unless the pre-registration is committed and the
# gpufe/ tree equals HEAD (apart from files listed in REGRUN_FOREIGN, default gpufe/verify/v17g_hold_restart.py: changed by another work
# line), runs the preflight load check on the script, records the code state before and after, and leaves a log and a .done marker.
# A name that already has a start record is refused: one run per registered name.
# usage: regrun.sh <registration.md> <run name> <script.py> [arguments ...]      (GPU: export CUDA_VISIBLE_DEVICES before the call)
# REGRUN_MIN_FREE_MIB=<n> (optional): refuse, WITHOUT using up the name, while the card has less than n MiB of free memory (a process that
# was stopped a moment ago still holds its memory; a registered design was lost this way on 2026-12-23).
# files: results/gpufe_verify/v2/logs/<run name>.{before,after}.txt, .log, .done (exit code inside)
set -u
ROOT=$(cd "$(dirname "$0")/../.." && pwd); cd "$ROOT/gpufe/verify" || exit 2
REG=$1; NAME=$2; SCRIPT=$3; shift 3
LOG=$ROOT/results/gpufe_verify/v2/logs; mkdir -p "$LOG"; FOREIGN=${REGRUN_FOREIGN:-gpufe/verify/v17g_hold_restart.py}
state() { date '+%F %T'; git -C "$ROOT" rev-parse --short HEAD; git -C "$ROOT" status --short gpufe; }
[ -f "$ROOT/$REG" ] || { echo "REFUSED: no registration file $REG"; exit 3; }
[ -n "$(git -C "$ROOT" log --oneline -1 -- "$REG")" ] && [ -z "$(git -C "$ROOT" status --short -- "$REG")" ] || { echo "REFUSED: registration $REG is not committed"; exit 3; }
DIRTY=$(git -C "$ROOT" status --short gpufe | awk '{print $2}' | grep -vxF "$FOREIGN")
[ -z "$DIRTY" ] || { echo "REFUSED: gpufe/ differs from HEAD: $DIRTY"; exit 3; }
[ -e "$LOG/$NAME.before.txt" ] && { echo "REFUSED: $NAME was started before (one run per registered name)"; exit 3; }
if [ -n "${REGRUN_MIN_FREE_MIB:-}" ]; then
  FREE=$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i "${CUDA_VISIBLE_DEVICES:-0}" 2>/dev/null | head -n 1 | tr -d ' ')
  [ "${FREE:-0}" -ge "$REGRUN_MIN_FREE_MIB" ] 2>/dev/null || { echo "REFUSED: card ${CUDA_VISIBLE_DEVICES:-0} has ${FREE:-unknown} MiB free, $REGRUN_MIN_FREE_MIB needed (the name is not used up)"; exit 3; }
fi
preflight "$SCRIPT" > "$LOG/$NAME.preflight.txt" 2>&1; grep -q "不通過 0 支" "$LOG/$NAME.preflight.txt" || { echo "REFUSED: preflight of $SCRIPT did not pass, see $LOG/$NAME.preflight.txt"; exit 3; }
{ state; echo "registration $REG"; echo "command: $SCRIPT $*"; echo "CUDA_VISIBLE_DEVICES=${CUDA_VISIBLE_DEVICES:-unset} OMP_NUM_THREADS=${OMP_NUM_THREADS:-unset}"; } > "$LOG/$NAME.before.txt"
/opt/tljh/user/bin/python3 "$SCRIPT" "$@" > "$LOG/$NAME.log" 2>&1; RC=$?
state > "$LOG/$NAME.after.txt"; echo "exit $RC $(date '+%F %T')" > "$LOG/$NAME.done"
tail -n 3 "$LOG/$NAME.log"; echo "regrun $NAME exit $RC"; exit $RC
