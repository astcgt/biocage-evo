#!/bin/bash
# Round-2 lane for FEBio + cuDSS (PI 2026-12-23: design evolution set up end to end). One lane = one GPU and a list of case ids, in order.
# It is ops/f13fric_lane.sh (friction) and the tied lane of the platform's 2026-12-12 smoke run, with the set names as arguments and the
# window keys READ from the registered settings classes (human_study/current_settings.json) instead of typed here.
#
#   r2_lane.sh fric <gpu> <insertion set> <case id> [...]
#       per case: (1) insertion of <insertion set>/<id> (h18, friction binary, environment of the insertion class). With this environment the same step
#                     also runs two windows inside the insertion folder after the insertion (platform h31); no round-2 program reads them.
#                     They are skipped when the insertion class carries the marker BIOCAGE_WINDOWS_BY_RESTART in restart_env (see SKIPVAR below).
#                     Limit R2_INS_CAP_S seconds (default 7200 = 120 min; PI 2026-12-23 item 85 (f); round-2 amendment 2026-12-23b): at the limit the step
#                     is stopped by ops/r2_cap_run.sh. Insertion log without a normal end -> "not computable (insertion, time limit)", no window is built.
#                     Insertion log with a normal end -> the limit met only the windows inside the folder: the case stays computable and goes on to (2);
#                 (2) h47 build of the window case <insertion set>rN/<id> from the t 3.5 checkpoint (keys of the window class);
#                 (3) the windows of R2_WINDOWS (default "extension flexion"), cap R2_CAP_S seconds each (default 21600).
#       No small-step replacement window here: no small-step class is registered for the round-2 sets (open point U6 of the platform runner).
#   r2_lane.sh tied <gpu> <prerun set> <split set> <design.json> <case id> [...]
#       per case: (1) tied prerun <prerun set>/<id> (h18, production binary, 4 threads); (2) platform runner build-tied --stage tied_split from that
#                 prerun; (3) tied split run <split set>/<id>. Retarget passes (as the first round's split3 / split4) are built after the read-out.
#
# One start per step: a step that was started and has no end record is marked interrupted and is NOT run again (the rule of the registered lanes).
# "Started" = the run folder holds started_at (the case starter writes it just before the solver). The case starter makes the run folder BEFORE its two
# refusals (exit 4 = preflight failed, exit 3 = no idle cores), so a folder alone proves nothing. A case that never started is NOT "not computable" and NOT
# "interrupted": the lane says NOT STARTED, lists it in <first set>_r2_not_started.txt, removes the folder of the refused start (only when it holds copies of
# the inputs and nothing else) and the next lane start tries the case again (round-2 amendment 2026-12-23c; audit finding D-20261223-66).
# Every FEBio start waits in scripts/5_compute/wait_quota.sh (32-core account quota). The placeholder in the shared scheduler is registered by the
# starter (ops/r2_start.sh), not here. Log: platform human_study/al_v2/<first set>_r2_lanes.log   last line: R2 LANE DONE ...
OPS="$(dirname "$(readlink -f "$0")")"; cd "$OPS/../../biocage_simulation_test_oct2026" || exit 1     # the platform repository beside this one
MODE=$1; G=$2; shift 2; A=human_study/al_v2
stamp() { date '+%m-%d %H:%M'; }
class_ok() { python -c "import json,sys; S=json.load(open('human_study/current_settings.json'))['classes']; sys.exit(0 if '$A/$1/' in S else 1)"; }
has() { compgen -G "$1" > /dev/null; }
started() { has "$1/${2}_gpu*/started_at"; }                 # started <set folder> <case id>
RN=${R2_RETRY_N:-36}; RS=${R2_RETRY_S:-600}; NSL=            # tries and wait after "no idle cores" (the two variables are for the self-test)
not_started() {   # not_started <set folder> <case id> <exit code of the case starter>: the case never started
  local d=$1/${2}_gpu$G c f=none
  case $3 in 3) c="no idle cores after $RN tries";; 4) c="the preflight failed at the case starter";; 124) c="the time limit came before the solver start";; *) c="the case starter ended with exit $3 before the solver start";; esac
  rm -f "$d/TIME_CAP_insertion" "$1/TIME_CAP_insertion_${2}_gpu"          # written by the limit wrapper; without a solver start it is no outcome of the design
  if [ -d "$d" ]; then if [ -z "$(find "$d" -type f ! -name '*.feb' ! -name '*.json' ! -name '*.npz' -print -quit)" ]; then rm -rf -- "$d"; f=removed; else f="kept: it holds other files"; fi; fi
  echo "$(stamp) $1 $2 NOT STARTED ($c): the case was not run. It is not 'not computable' and not 'interrupted'; the next lane start tries it again (folder of the refused start: $f)"
  echo "$(date '+%Y-%m-%d %H:%M') $1 $2 gpu $G: $c" >> $NSF; NSL="$NSL $2"
}
[ "$MODE" = fric ] || [ "$MODE" = tied ] || { echo "usage: r2_lane.sh fric <gpu> <insertion set> <id>... | tied <gpu> <prerun set> <split set> <design.json> <id>..."; exit 2; }

if [ "$MODE" = fric ]; then
  SKIPVAR=BIOCAGE_WINDOWS_BY_RESTART   # a marker name, read by no solver. When the insertion class names it in restart_env, the lane does NOT hand it to the insertion step:
  # platform h31_split_run.py then finds a key of restart_env missing from the environment, stops after the insertion (windows_skipped.json) and runs no window
  # inside the insertion folder. Without the marker in the class nothing changes (PI 2026-12-23, pending item 89 (b); round-2 amendment 2026-12-23e).
  S=$1; shift; WS=${S}rN; C=${R2_THREADS:-6}; CAP=${R2_CAP_S:-21600}; ICAP=${R2_INS_CAP_S:-7200}; WINDOWS=${R2_WINDOWS:-extension flexion}     # 6 threads = the process-G lanes; R2_THREADS only for a test run that must fit a smaller gap in the quota
  exec >> $A/${S}_r2_lanes.log 2>&1; NSF=$A/${S}_r2_not_started.txt
  class_ok $S && class_ok $WS || { echo "$(stamp) REFUSED: settings class of $S or $WS is not registered"; exit 3; }
  # window keys = the four keys of the platform runner (H51_KEY_ORDER) with the values of the registered WINDOW class; insertion environment = restart_env of the INSERTION class
  mapfile -t WKEYS < <(python -c "
import json
S = json.load(open('human_study/current_settings.json'))['classes']['$A/$WS/']
for k in ('restart_env', 'window_drive_mode', 'window_min_residual', 'window_max_ups'): print(k + '=' + json.dumps(S[k]))")
  mapfile -t IENV < <(python -c "
import json
S = json.load(open('human_study/current_settings.json'))['classes']['$A/$S/']
for k, v in (S.get('restart_env') or {}).items():
    if k != '$SKIPVAR': print(f'{k}={v}')")
  [ ${#WKEYS[@]} -eq 4 ] || { echo "$(stamp) REFUSED: window keys not readable from the class of $WS"; exit 3; }
  echo "$(stamp) R2 LANE START fric gpu $G set $S window set $WS cases $* windows [$WINDOWS] window keys ${WKEYS[*]} insertion env ${IENV[*]}"
  runwin() {   # runwin <window case dir> <window> -> 0 normal end; 1 error end or cap; 2 never started; 3 interrupted earlier
    local W=$1 w=$2 sfx=_$2 rc tries=0; [ $w = extension ] && sfx=
    if [ -f $W/resources$sfx.json ]; then grep -q '"normal": true' $W/resources$sfx.json && [ ! -f $W/TIME_CAP_$w ] && return 0; return 1; fi
    if [ -f $W/started_at$sfx ]; then echo "$(stamp) $W $w was started and has no end record: interrupted, NOT rerun"; touch $W/INTERRUPTED_not_rerun_$w; return 3; fi
    while :; do
      bash scripts/5_compute/wait_quota.sh $C; echo "$(stamp) $W $w start on GPU $G"
      timeout -s TERM $CAP python scripts/5_compute/h47_restart_pilot.py run $W $G $C $w; rc=$?
      [ -f $W/started_at$sfx ] && break
      tries=$((tries+1)); echo "$(stamp) $W $w not started (h47 exit $rc, refused before the start): retry $tries of 36 in 10 min"
      [ $tries -ge 36 ] && { echo "$(stamp) $W $w gave up: never started"; touch $W/NOT_STARTED_$w; return 2; }
      python -c "import sys; sys.path.insert(0, 'scripts/5_compute'); import h24_preflight as h; h.valid('$W') or print('preflight refreshed', h.check('$W')['ok'])"
      sleep 600
    done
    if [ $rc -eq 124 ]; then
      for q in $(pgrep -u "$(id -u)" -x febio4); do [ "$(readlink /proc/$q/cwd)" = "$(readlink -f $W/w_$w)" ] && kill $q; done
      echo "$(stamp) $W $w stopped at the cap of $CAP s"; touch $W/TIME_CAP_$w
    fi
    echo "$(stamp) $W $w ended (h47 exit $rc): $(tr -d '\n ' < $W/resources$sfx.json 2>/dev/null | cut -c1-140)"
    [ -f $W/resources$sfx.json ] && grep -q '"normal": true' $W/resources$sfx.json && [ ! -f $W/TIME_CAP_$w ] && return 0
    return 1
  }
  for p in "$@"; do
    I=$A/$S; W=$A/$WS/$p
    if started $I $p; then
      # end record of the insertion step: the resources file, or one of the two markers of the time limit (a step stopped at the limit writes no resources file)
      if ! has "$I/${p}_gpu*/resources.json" && ! has "$I/${p}_gpu*/TIME_CAP_insertion" && ! has "$I/${p}_gpu*/LIMIT_after_insertion_end"; then echo "$(stamp) $p insertion was started and has no end record: interrupted, NOT rerun"; continue; fi
    else
      bash scripts/5_compute/wait_quota.sh $C; echo "$(stamp) $p insertion start on GPU $G"
      n=0; while :; do   # exit 3 of the case starter = no idle cores (wait and try again); 4 = h24 gate failed (h18 renews a stale preflight itself)
        env -u $SKIPVAR "${IENV[@]}" BIOCAGE_FEBIO=$PWD/third_party/FEBio/cbuild_fric/bin/febio4 bash "$OPS/r2_cap_run.sh" $ICAP "$I/${p}_gpu*" TIME_CAP_insertion phase case.log LIMIT_after_insertion_end -- python scripts/5_compute/h18_run_gpu_case.py $G $I/$p $C; rc=$?
        [ $rc -ne 3 ] && break; n=$((n+1)); [ $n -ge $RN ] && break; sleep $RS; bash scripts/5_compute/wait_quota.sh $C; done
      if ! started $I $p; then not_started $I $p $rc; continue; fi
      rj=$(ls $I/${p}_gpu*/resources.json 2>/dev/null | head -1); echo "$(stamp) $p insertion step ended: $([ -n "$rj" ] && tr -d '\n ' < $rj | cut -c1-160 || echo 'no resources file (stopped at the limit)')"
    fi
    # time limit of the insertion (R2_INS_CAP_S, default 7200 s = 120 min; round-2 amendments 2026-12-23a and 23b): an insertion that did not end inside the limit
    # is not computable. No window is built from it.
    if has "$I/${p}_gpu*/TIME_CAP_insertion"; then echo "$(stamp) $p insertion did not end inside the limit of $ICAP s: not computable (insertion, time limit); no window is built"; continue; fi
    has "$I/${p}_gpu*/LIMIT_after_insertion_end" && echo "$(stamp) $p the limit of $ICAP s came after the normal end of the insertion: the windows inside the insertion folder were stopped (no round-2 program reads them); the case stays computable"
    src=$(ls -d $I/${p}_gpu* 2>/dev/null | head -1)
    # the checkpoint is used only after a NORMAL end of the insertion: the solver writes case.dmp at the end of every step of the deck, so a stalled or failed
    # insertion also leaves a case.dmp (of an earlier time). The "normal" field of the insertion's resources file is not used (it reads the wrong log in some folders).
    if [ -z "$src" ] || ! tail -c 4000 $src/case.log 2>/dev/null | grep -q 'N O R M A L   T E R M I N A T I O N'; then echo "$(stamp) $p no normal end of the insertion: not computable (insertion); no window is built"; continue; fi
    if [ ! -f $src/case.dmp ]; then echo "$(stamp) $p no checkpoint after the insertion: not computable (insertion)"; continue; fi
    if [ ! -f $W/preflight.json ]; then
      python scripts/5_compute/h47_restart_pilot.py build $W $src "${WKEYS[@]}" || { echo "$(stamp) $p window build REFUSED: skipped"; continue; }
    fi
    for w in $WINDOWS; do runwin $W $w; echo "$(stamp) $p $w window status $?"; done
  done
  echo "$(stamp) R2 LANE DONE fric gpu $G set $S: $*${NSL:+ | NOT STARTED (to be run by the next lane start):$NSL}"; touch $A/${S}_r2_lane_gpu${G}_$(echo "$*" | tr ' :' '_-' | cut -c1-120).done
else
  PS=$1; SS=$2; DESIGN=$3; shift 3; C=4
  exec >> $A/${PS}_r2_lanes.log 2>&1; NSF=$A/${PS}_r2_not_started.txt
  echo "$(stamp) R2 LANE START tied gpu $G prerun set $PS split set $SS design $DESIGN cases $*"
  run() {   # <set> <case id>: one start; exit 3 of h18 = refused before the start (wait and retry); 0 ended; 2 never started; 3 interrupted earlier
    if has "$A/$1/${2}_gpu*/resources.json"; then return 0; fi
    if started $A/$1 $2; then echo "$(stamp) $1 $2 was started and has no end record: interrupted, NOT rerun"; return 3; fi
    bash scripts/5_compute/wait_quota.sh $C; echo "$(stamp) $1 $2 start on GPU $G"
    local n=0 rc; while :; do python scripts/5_compute/h18_run_gpu_case.py $G $A/$1/$2 $C; rc=$?; [ $rc -ne 3 ] && break; n=$((n+1)); [ $n -ge $RN ] && break; sleep $RS; bash scripts/5_compute/wait_quota.sh $C; done
    if ! started $A/$1 $2; then not_started $A/$1 $2 $rc; return 2; fi
    echo "$(stamp) $1 $2 ended: $(tr -d '\n ' < $(ls $A/$1/${2}_gpu*/resources.json 2>/dev/null | head -1) 2>/dev/null | cut -c1-160)"
  }
  for p in "$@"; do run $PS $p; done
  need=0; for p in "$@"; do [ -f $A/$SS/$p/case.feb ] || need=1; done
  if [ $need = 1 ]; then
    python scripts/5_compute/h63_new_design_runner.py build-tied $DESIGN --set $SS --stage tied_split --prerun $PS || { echo "$(stamp) split build REFUSED / FAILED for $DESIGN: stop"; exit 1; }
  fi
  for p in "$@"; do [ -f $A/$SS/$p/case.feb ] && run $SS $p; done
  echo "$(stamp) R2 LANE DONE tied gpu $G sets $PS $SS: $*${NSL:+ | NOT STARTED (to be run by the next lane start):$NSL}"; touch $A/${PS}_r2_lane_gpu${G}_$(echo "$*" | tr ' :' '_-' | cut -c1-120).done
fi
