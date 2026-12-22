#!/bin/bash
# MURAMPG lane (pre-registration results/method/fric/MURAMPG_PREREGISTRATION.md): friction ramp test of one pass-list design from the process-G insertion.
# Steps: (1) process-G insertion with the ramp deck, human_study/al_v2/pilot_murampG/<design> (h18 with cbuild_fric and stick memory on). The class also
#            declares BIOCAGE_WINDOWS_BY_RESTART in restart_env; this step does NOT export it, so h31 stops after the insertion (windows_skipped.json)
#            and writes the t 3.5 checkpoint. The FEBio build reads only BIOCAGE_STICK_MEMORY and BIOCAGE_CAGE_LAUGON; the extra name is a marker.
#        (2) h47 build of the window case pilot_murampGr/<design> (same parameters; the deck must be byte-identical; h24 must pass),
#        (3) the six windows, one run each (h47 run exports the restart_env of the class), 6-hour cap per window.
# runwin() is the function of ops/g56_lane.sh, unchanged. Restart-safe and ONE run per step: a started step without an end record is marked
# interrupted and NOT rerun. No small-step replacement windows in this study.
# usage: murampg_lane.sh <gpu> <design>     log: platform human_study/al_v2/pilot_murampGr_lane_<design>.log     last line: MURAMPG LANE DONE <design>
cd "$(dirname "$(readlink -f "$0")")/../../biocage_simulation_test_oct2026" || exit 1     # the platform repository beside this one
G=$1; p=$2; C=6; A=human_study/al_v2; I=$A/pilot_murampG; W=$A/pilot_murampGr/$p
exec >> $A/pilot_murampGr_lane_$p.log 2>&1
stamp() { date '+%m-%d %H:%M'; }
runwin() {   # runwin <window case dir> <window> -> 0 normal end; 1 error end or 6-hour cap; 2 never started (h47 refused); 3 interrupted earlier
  local W=$1 w=$2 sfx=_$2 rc tries=0; [ $w = extension ] && sfx=
  if [ -f $W/resources$sfx.json ]; then grep -q '"normal": true' $W/resources$sfx.json && [ ! -f $W/TIME_CAP_$w ] && return 0; return 1; fi
  if [ -f $W/started_at$sfx ]; then echo "$(stamp) $W $w was started and has no end record: interrupted, NOT rerun"; touch $W/INTERRUPTED_not_rerun_$w; return 3; fi
  while :; do
    bash scripts/5_compute/wait_quota.sh $C; echo "$(stamp) $W $w start on GPU $G"
    timeout -s TERM 21600 python scripts/5_compute/h47_restart_pilot.py run $W $G $C $w; rc=$?
    [ -f $W/started_at$sfx ] && break
    # 2026-12-15 (QA D-20261215-17): h47 refused BEFORE the start (no valid preflight, or not enough idle cores): the window was never run, so it is
    # not a failed window and gets no small-step replacement. Refresh the preflight if a gate file changed, wait, retry (at most 36 times = 6 h).
    tries=$((tries+1)); echo "$(stamp) $W $w not started (h47 exit $rc, refused before the start): retry $tries of 36 in 10 min"
    [ $tries -ge 36 ] && { echo "$(stamp) $W $w gave up: never started"; touch $W/NOT_STARTED_$w; return 2; }
    python -c "import sys; sys.path.insert(0, 'scripts/5_compute'); import h24_preflight as h; h.valid('$W') or print('preflight refreshed', h.check('$W')['ok'])"
    sleep 600
  done
  if [ $rc -eq 124 ]; then
    for q in $(pgrep -u "$(id -u)" -x febio4); do [ "$(readlink /proc/$q/cwd)" = "$PWD/$W/w_$w" ] && kill $q; done
    echo "$(stamp) $W $w stopped at the 6-hour cap"; touch $W/TIME_CAP_$w
  fi
  echo "$(stamp) $W $w ended (h47 exit $rc): $(tr -d '\n ' < $W/resources$sfx.json 2>/dev/null | cut -c1-140)"
  [ -f $W/resources$sfx.json ] && grep -q '"normal": true' $W/resources$sfx.json && [ ! -f $W/TIME_CAP_$w ] && return 0
  return 1
}

if ! ls $I/${p}_gpu*/resources.json > /dev/null 2>&1; then
  if ls -d $I/${p}_gpu* > /dev/null 2>&1; then echo "$(stamp) $p insertion was started and has no end record: interrupted, NOT rerun"; echo "$(stamp) MURAMPG LANE DONE $p"; exit 0; fi
  bash scripts/5_compute/wait_quota.sh $C; echo "$(stamp) $p insertion start on GPU $G"
  while :; do
    env -u BIOCAGE_WINDOWS_BY_RESTART -u BIOCAGE_RIGID_STATIC_REST BIOCAGE_FEBIO=$PWD/third_party/FEBio/cbuild_fric/bin/febio4 BIOCAGE_STICK_MEMORY=1 \
        python scripts/5_compute/h18_run_gpu_case.py $G $I/$p $C; rc=$?
    [ $rc -ne 3 ] && break                                                     # 3 = too few idle cores, nothing started: wait and try again
    sleep 600; bash scripts/5_compute/wait_quota.sh $C
  done
  if ! ls -d $I/${p}_gpu* > /dev/null 2>&1; then echo "$(stamp) $p insertion NOT started (h18 exit $rc): nothing was run; correct the cause and start the lane again"; echo "$(stamp) MURAMPG LANE STOPPED $p"; exit 0; fi
  echo "$(stamp) $p insertion ended: $(tr -d '\n ' < $(ls $I/${p}_gpu*/resources.json 2>/dev/null | head -1) 2>/dev/null | cut -c1-160)"
fi
src=$(ls -d $I/${p}_gpu* 2>/dev/null | head -1)
if [ -z "$src" ] || [ ! -f $src/case.dmp ]; then echo "$(stamp) $p no checkpoint after the insertion: not computable (insertion)"; echo "$(stamp) MURAMPG LANE DONE $p"; exit 0; fi
if [ ! -f $src/windows_skipped.json ]; then echo "$(stamp) $p the insertion step did not stop before the windows (no windows_skipped.json): windows NOT run"; echo "$(stamp) MURAMPG LANE DONE $p"; exit 0; fi
if [ ! -f $W/preflight.json ]; then
  python scripts/5_compute/h47_restart_pilot.py build $W $src || { echo "$(stamp) $p window build REFUSED: no window run"; echo "$(stamp) MURAMPG LANE DONE $p"; exit 0; }
fi
for w in extension flexion LB_right LB_left AR_left AR_right; do runwin $W $w; done
echo "$(stamp) MURAMPG LANE DONE $p"
