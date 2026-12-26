#!/bin/bash
# Driver of the look at the running slide (results/gpufe_verify/v2/GPUFE_SLIDE_PREREGISTRATION.md; read-out fit_slide_read.py).
# It needs no session: start it in tmux and leave it.
#   bash fit_slide_queue.sh           the registered runs (names slide_*)
#   bash fit_slide_queue.sh standin   two short runs on a tuning design under names dev_slide_*: the whole path once
# What it does: gate (registration committed and unchanged, gpufe/ equal to HEAD, preflight without a failure, names
# not used), one list file per run, one job per run in the account's shared scheduler (gpusched, priority below the
# other projects; the scheduler gives the card, the lane fit_lane.sh runs and reads the run), then it waits for the
# markers, drops the cached copies of the plot files of each finished run, and at the end runs the read-out once.
# Markers in the lane folder: <name>.done (lane), <name>.lost (the job left the scheduler without a marker),
# YIELD (usage limit reached: no new run), FROZEN_CHANGED (gpufe/ changed after the start: no read-out), read.done.
set -u
MODE=${1:-reg}; HERE=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$HERE/../.." && pwd); V2=$ROOT/results/gpufe_verify/v2
AL=$(cd "$ROOT/../biocage_simulation_test_oct2026/human_study/al_v2" && pwd) || exit 2
PY=/opt/tljh/user/bin/python3; CAP_S=${SLIDE_CAP_S:-14400}; REGFILE=results/gpufe_verify/v2/GPUFE_SLIDE_PREREGISTRATION.md
# must points of a run: the deck's own 0.005 grid from 3.5 up to <fine from>, then every <h> up to <end>. (With must points the
# solver takes one increment per interval and drops the deck's own grid, so the coarse part has to be written out.)
grid() { $PY -c "import sys; a, b, h = map(float, sys.argv[1:]); c = [3.5 + 0.005 * i for i in range(1, int(round((a - 3.5) / 0.005)) + 1)]; f = [a + i * h for i in range(1, int(round((b - a) / h)) + 1)]; print('[' + ','.join('%.5f' % x for x in c + f) + ']')" "$@"; }
NAMES=()
add() { NAMES+=("$1"); echo "$1 $2 $3 $4" > "$S/list_$1.txt"; }     # <run name> <case.feb> <time limit s> <options>
C3="rigid_force_sum=true stop_at=3.84"; C38="rigid_force_sum=true stop_at=3.88"   # each stops just after its range-of-motion point (3.8316 and 3.8742 in the full runs)
case "$MODE" in
  reg) S=$V2/logs/slide; PRE=slide_; MAIN=p003; CTRL=p038; REGBASE=scr2_p003_ext; mkdir -p "$S"
    D=$AL/pilot_mu03Grdt/p003/w_extension/case.feb; R="resume=\"$V2/runs/scr2_p003_ext/snap_t3.5.pt\""
    E=$AL/pilot_g56Grdt/p038/w_extension/case.feb;  Q="resume=\"$V2/runs/dev_scr2s_p038_ext/snap_t3.5.pt\""
    add ${PRE}p003_base      "$D" 1200 "$C3 $R"
    add ${PRE}p003_g0010     "$D" 2700 "$C3 $R time_points=$(grid 3.60 3.84 0.001)"
    add ${PRE}p003_g0005     "$D" 3600 "$C3 $R time_points=$(grid 3.60 3.84 0.0005)"
    add ${PRE}p003_g00025    "$D" 5400 "$C3 $R time_points=$(grid 3.60 3.84 0.00025)"
    add ${PRE}p003_law       "$D" 1200 "$C3 $R friction_anchor=\"return_map_law\""
    add ${PRE}p003_law_g0010 "$D" 2700 "$C3 $R friction_anchor=\"return_map_law\" time_points=$(grid 3.60 3.84 0.001)"
    add ${PRE}p038_base      "$E" 1200 "$C38 $Q"
    add ${PRE}p038_g0010     "$E" 2700 "$C38 $Q time_points=$(grid 3.60 3.88 0.001)" ;;
  standin) S=$V2/logs/slide_standin; PRE=dev_slide_; MAIN=p038; CTRL=; REGBASE=dev_scr2s_p038_ext; mkdir -p "$S"
    E=$AL/pilot_g56Grdt/p038/w_extension/case.feb;  Q="resume=\"$V2/runs/dev_scr2s_p038_ext/snap_t3.5.pt\""
    add ${PRE}p038_base      "$E" 1200 "$C38 $Q"
    add ${PRE}p038_g0010     "$E" 1200 "$C38 $Q time_points=$(grid 3.84 3.88 0.001)" ;;
  *) echo "usage: bash fit_slide_queue.sh [standin]"; exit 2 ;;
esac
A=$S/driver.log; say() { echo "$(date '+%F %T') $*" >> "$A"; }
cd "$HERE" || exit 2
say "driver start, mode $MODE, ${#NAMES[@]} runs"
# ---- gate
pf="v20_window.py fit_read.py"
if [ "$MODE" = reg ]; then pf="$pf fit_slide_read.py"
  git -C "$ROOT" ls-files --error-unmatch "$REGFILE" > /dev/null 2>&1 && git -C "$ROOT" diff --quiet HEAD -- "$REGFILE" || { say "REFUSED: the registration is not committed or was changed"; exit 1; }
fi
git -C "$ROOT" diff --quiet HEAD -- gpufe ':!gpufe/verify/v17g_hold_restart.py' || { say "REFUSED: gpufe/ differs from HEAD"; exit 1; }
[ -z "$(git -C "$ROOT" ls-files --others --exclude-standard gpufe)" ] || { say "REFUSED: a file under gpufe/ is not committed"; exit 1; }
# shellcheck disable=SC2086
preflight $pf > "$S/preflight.txt" 2>&1
grep -q "不通過 0 支" "$S/preflight.txt" || { say "REFUSED: preflight did not pass, see $S/preflight.txt"; exit 1; }
[ -e "$S/START_COMMIT" ] || git -C "$ROOT" rev-parse HEAD > "$S/START_COMMIT"
say "gate ok at $(git -C "$ROOT" rev-parse --short HEAD) (preflight: no failure), start commit $(cut -c1-7 "$S/START_COMMIT")"
# ---- one scheduler job per run
insched() { echo "$ST" | awk -v j="$1" '/^=== (佇列|執行中)/{f=1; next} /^=== /{f=0} f && $2==j{n++} END{exit !(n>0)}'; }
ST=$(timeout 60 gpusched status 2>/dev/null) || { say "REFUSED: the scheduler gave no status"; exit 1; }
for n in "${NAMES[@]}"; do
  if [ -e "$S/$n.done" ] || [ -e "$V2/v20_window_$n.json" ]; then say "$n has a marker or a report: not queued again"; continue; fi
  if insched "$n"; then say "$n is in the scheduler already"; continue; fi
  ( cd "$ROOT" && gpusched add --res gpu --vram 10000 --ram 3000 --threads 1 --priority -10 --project biocage --name "$n" --done "test -e '$S/$n.done'" \
      --cmd "env -u FIT_CARDS FIT_THREADS=1 FIT_MIN_FREE_MIB=10000 FIT_EXTRACT=0 FIT_DROP_XPLT=0 bash gpufe/verify/fit_lane.sh '$S' '$S/list_$n.txt'" ) >> "$A" 2>&1 \
    || { say "the scheduler did not take $n"; exit 1; }
  say "$n queued"
done
# ---- wait for the markers
declare -A GONE
while :; do
  left=0; ST=$(timeout 60 gpusched status 2>/dev/null) || ST=
  for n in "${NAMES[@]}"; do
    if [ -e "$S/$n.done" ]; then
      if [ ! -e "$S/$n.cache" ]; then
        for f in "$V2/runs/$n/case.xplt" "$(dirname "$(awk '{print $2}' "$S/list_$n.txt")")/case.xplt"; do [ -e "$f" ] && vmtouch -q -e "$f"; done
        touch "$S/$n.cache"; say "$n done ($(cat "$S/$n.done")); cached copies of its plot files dropped"
      fi; continue
    fi
    [ -e "$S/$n.lost" ] && continue
    left=$((left + 1))
    if [ -n "$ST" ] && ! insched "$n"; then GONE[$n]=$(( ${GONE[$n]:-0} + 1 )); else GONE[$n]=0; fi
    [ "${GONE[$n]}" -ge 5 ] && { touch "$S/$n.lost"; say "$n is neither waiting nor running in the scheduler and wrote no marker: lost"; }
  done
  [ $left -eq 0 ] && break
  used=$(grep -E ' seconds [0-9]+$' "$S/lane.log" 2>/dev/null | awk '{s += $NF} END{print s + 0}')
  [ "$used" -ge "$CAP_S" ] && [ ! -e "$S/YIELD" ] && { touch "$S/YIELD"; say "usage $used s reached the limit $CAP_S s: YIELD written, no new run"; }
  sleep 60
done
say "all runs have a marker or are lost"
# ---- read-out, once
git -C "$ROOT" diff --quiet "$(cat "$S/START_COMMIT")" -- gpufe ':!gpufe/verify/v17g_hold_restart.py' || { touch "$S/FROZEN_CHANGED"; say "gpufe/ changed after the start: no read-out"; exit 1; }
$PY fit_slide_read.py prefix=$PRE main=$MAIN ${CTRL:+control=$CTRL} regbase=$REGBASE > "$S/read.txt" 2>&1; rc=$?
say "read-out rc $rc: $(grep '^verdict' "$S/read.txt" | head -n 1)"; touch "$S/read.done"; say "driver end"
