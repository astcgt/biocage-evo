#!/bin/bash
# CYC24R lane = ONE segment: the second computation of cycles 17 to 24 of p110 (pre-registration results/method/e10/CYC24R_PREREGISTRATION.md; PI pending
# item 112 A, option 甲). Case human_study/al_v2/pilot_cyc24G/p110r (ops/cyc24r_build.py), leg S3; leg S3b = the ONE further start when S3 was stopped
# from OUTSIDE. The rules are those of ops/cyc24_lane.sh for one segment: h24, pre-start check, card under the lock all biocage lanes share, placeholder in
# the shared scheduler, 32-core quota, 72 h cap, mechanism gate (C3 rotation and leg records only). Different from that lane:
#   - one segment, no hand-over;
#   - the hold file human_study/al_v2/gap_1208/cyc24r_hold_p110 stops the lane too, not only the start program;
#   - the plot file is NOT moved to the archive by the lane (account rule of 2026-12-30: the storage line moves large files).
# The same as there: a card query that fails never makes a card free; GPU 0, 2 and 3 are never chosen (functions ask .. oomk: same text, tested).
# A leg that ended by itself (error, cap, gate not met, killed while this lane lived) is never started again.
# Last line of the log:  CYC24R LANE DONE: <how>      ready for the read        CYC24R LANE STOPPED: <why>   ALERT_<name> in the case folder; a person
# usage: bash ops/cyc24r_start.sh   (it starts: tmux new-session -d -s biocage_cyc24r_p110 "cd <evo> && bash ops/cyc24r_lane.sh")
# log: platform human_study/al_v2/gap_1208/lane_cyc24r_p110.log
# Walk on stand-ins (no FEBio, never in the platform tree): CYC24R_DRY=1 CYC24R_ROOT=<tree> CYC24R_RUN='<stand-in for relay_run.py>' [CYC24R_CAP=<s>]
#   [CYC24R_RETRIES=<n>] [CYC24R_LOCK_S=<s>]; it skips the card rule, the placeholder, the quota, the disk and the h24 check.
EVO="$(dirname "$(readlink -f "$0")")/.."; EVO="$(readlink -f "$EVO")"
REAL=/raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026
p=p110; other=p094
ROOT=$REAL; RUN="python3 $EVO/ops/relay_run.py"; CAP=$(( 72 * 3600 )); RETRIES=36; RSLEEP=600; POLL=60; LOCK_S=180; DRY=""; RARG=""
if [ "${CYC24R_DRY:-}" = 1 ]; then
  ROOT=$(readlink -f "${CYC24R_ROOT:?CYC24R_DRY needs CYC24R_ROOT}"); [ "$ROOT" = "$REAL" ] && { echo "CYC24R_DRY needs a root that is not the platform repository"; exit 2; }
  DRY=1; RUN=${CYC24R_RUN:?CYC24R_DRY needs CYC24R_RUN}; CAP=${CYC24R_CAP:-$CAP}; RETRIES=${CYC24R_RETRIES:-2}; LOCK_S=${CYC24R_LOCK_S:-180}; RSLEEP=1; POLL=1; RARG=$ROOT
fi
cd "$ROOT" || exit 1
A=human_study/al_v2; G=$A/gap_1208; CD=$A/pilot_cyc24G/p110r; C=6; S=biocage_cyc24r_p110; NEED_GB=200; READ="python3 $EVO/ops/cyc24r_read.py"; LOG=$G/lane_cyc24r_p110.log
LOCK=$G/card_pick.lock      # shared by all biocage lanes: the same path in every lane program
exec >> $LOG 2>&1
stamp() { date '+%m-%d %H:%M'; }
fin()  { echo "$(stamp) CYC24R LANE DONE: $1"; exit 0; }
halt() { [ -d $CD ] && echo "$1 ($(date '+%F %T'))" > $CD/ALERT_$2; echo "$(stamp) ALERT $2: $1"; echo "$(stamp) CYC24R LANE STOPPED: $1"; exit 0; }
grep -q "CYC24R LANE DONE" $LOG 2>/dev/null && { echo "$(stamp) lane called again after its done line: nothing started"; exit 0; }
[ -e $G/cyc24r_hold_p110 ] && { echo "$(stamp) hold file $G/cyc24r_hold_p110 is there: nothing started"; exit 0; }
[ -f $CD/relay_legs.json ] || halt "the case is not built (ops/cyc24r_build.py): nothing run" NOT_BUILT
[ -z "$DRY" ] && [ -f "$EVO/results/method/e10/cyc24r.json" ] && halt "the study was read (results/method/e10/cyc24r.json): nothing run" READ_EXISTS
[ -z "$DRY" ] && ! tmux has-session -t "=$S" 2>/dev/null && halt "the lane is not inside tmux session $S (its placeholder lives with that session): start it with ops/cyc24r_start.sh" NO_SESSION
echo "$(stamp) lane start (process $$)"

ask()   { timeout -k 5 60 nvidia-smi "$@" 2>/dev/null; }      # non-zero when the query fails or does not answer in time
idle()  { local o; o=$(ask -i $1 --query-compute-apps=pid --format=csv,noheader) || return 1; [ -z "$o" ] && light $1 any; }   # no process AND the card itself answers with numbers
light() {   # light <card> [any]: the card answers with two numbers and is under the limits ("any": the numbers alone are asked for)
  local o u m; o=$(ask -i $1 --query-gpu=utilization.gpu,memory.used --format=csv,noheader,nounits) || return 1
  read u m <<< "$(echo "$o" | tr -d ',')"; case "$u" in ''|*[!0-9]*) return 1;; esac; case "$m" in ''|*[!0-9]*) return 1;; esac
  [ "${2:-}" = any ] || { [ "$u" -le 25 ] && [ "$m" -lt 20000 ]; }
}
held()  { [ "$(cat $G/cyc24_gpu_$other 2>/dev/null)" = "$1" ] && ! grep -q "CYC24 LANE DONE $other\|CYC24 LANE STOPPED $other" $G/lane_cyc24_$other.log 2>/dev/null; }
pick() {   # pick [write]: prints "<card> <idle|light>" or nothing. "write" (the caller holds the shared card lock) records the choice in the card file
  local c k how=""
  [ -n "$DRY" ] && { echo "9 idle"; return; }
  k=$(cat $G/cyc24r_gpu_$p 2>/dev/null); case "$k" in 5|4|1|6) ;; *) k="";; esac
  for c in $k 5 4 1 6; do held $c && continue; idle $c && { how="$c idle"; break; }; done
  [ -z "$how" ] && for c in $k 5 4 1 6; do held $c && continue; light $c && { how="$c light"; break; }; done
  [ -n "$how" ] && [ "${1:-}" = write ] && echo ${how% *} > $G/cyc24r_gpu_$p
  echo $how
}
seen() {   # seen <leg> <card>: the FEBio process of this leg is in the compute-process list of the card
  [ -n "$DRY" ] && { [ -f $CD/started_at_$1 ]; return; }
  local q; q=$(orphan $1) || return 1
  ask -i $2 --query-compute-apps=pid --format=csv,noheader | tr -d ' ' | grep -qx "$q"
}
oomk() { awk '$1 == "oom_kill" {print $2}' "/sys/fs/cgroup$(sed -n 's/^0:://p' /proc/self/cgroup)/memory.events" 2>/dev/null; }   # out-of-memory kills of the account so far
hold() {   # the placeholder of this lane in the shared scheduler; a leg starts only when it is running
  [ -n "$DRY" ] && return 0
  gpusched status 2>/dev/null | grep -q "hold_$S " || ( gpusched add --res cpu --threads $C --ram 64 --project biocage --name hold_$S --cmd "bash scripts/5_compute/gpusched_hold.sh $S" > /dev/null 2>&1 )
  local n=0
  until gpusched status 2>/dev/null | grep "hold_$S " | grep -q "存活"; do n=$((n+1)); [ $n -eq 1 ] && echo "$(stamp) waiting for the placeholder hold_$S in the shared scheduler"; sleep 20; done
}
disk() {   # the leg writes 150 to 185 GB
  [ -n "$DRY" ] && return 0
  local f
  while :; do
    f=$(df -BG --output=avail $A | tail -1 | tr -dc 0-9); [ "${f:-0}" -ge $NEED_GB ] && { rm -f $CD/WAIT_DISK; return 0; }
    [ -f $CD/WAIT_DISK ] || { echo "$(stamp) free space $f GB is under $NEED_GB GB: the leg WAITS"; date '+%F %T' > $CD/WAIT_DISK; }
    sleep 600
  done
}
pre() { [ -n "$DRY" ] && return 0; python3 -c "import sys; sys.path.insert(0, 'scripts/5_compute'); import h24_preflight as h; sys.exit(0 if (h.valid('$CD') or h.check('$CD')['ok']) else 1)"; }
orphan() { local q; for q in $(pgrep -u "$(id -u)" -x febio4); do [ "$(readlink /proc/$q/cwd 2>/dev/null)" = "$PWD/$CD/w_$1" ] && { echo $q; return 0; }; done; return 1; }
run_leg() {   # run_leg <leg>: 0 = the leg has an end record; 1 = it was started and has none (cap or launcher end); the lane stops when it never starts
  local L=$1 rc tries=0 g how n waited="" pid t0 w o0 o1 e sawit
  while :; do
    disk
    pre || halt "the h24 preflight of $CD does not pass: leg $L not started" PREFLIGHT_$L
    $READ --prestart $L $RARG > $CD/prestart_$L.log 2>&1 || halt "the pre-start check of leg $L did not pass (see $CD/prestart_$L.json): not started" PRESTART_$L
    while :; do read g how <<< "$(pick)"; [ -n "$g" ] && break; [ -z "$waited" ] && { echo "$(stamp) leg $L: no card meets the rule, waiting"; waited=1; }; sleep $POLL; done
    hold
    [ -z "$DRY" ] && bash scripts/5_compute/wait_quota.sh $C
    # the card is chosen again under the lock all biocage lanes share; the lock is kept until this leg's FEBio process shows on the card (at most LOCK_S)
    w=$SECONDS; exec 9> $LOCK; flock 9; t0=$SECONDS; w=$((t0 - w)); [ $w -ge 5 ] && echo "$(stamp) leg $L: waited $w s for the card lock"
    read g how <<< "$(pick write)"
    if [ -z "$g" ]; then flock -u 9; exec 9>&-; echo "$(stamp) leg $L: the card was taken while the lane waited, choosing again"; waited=""; sleep $POLL; continue; fi
    n=0; [ -z "$DRY" ] && n=$(ask -i $g --query-compute-apps=pid --format=csv,noheader | grep -c .)
    echo "$(stamp) leg $L start on GPU $g ($how at the choice; compute processes on the card now: $n)"
    o0=$(oomk)
    timeout -s TERM $CAP $RUN $CD $g $C $L 9>&- & pid=$!
    while :; do
      seen $L $g && { sawit=yes; break; }
      [ $((SECONDS - t0)) -ge $LOCK_S ] && { sawit="no, the time limit of the lock ($LOCK_S s) came first"; break; }
      kill -0 $pid 2>/dev/null || { sawit="no, the launcher ended first"; break; }
      sleep 1
    done
    flock -u 9; exec 9>&-; echo "$(stamp) leg $L: card lock released after $((SECONDS - t0)) s (own process seen on the card: $sawit)"
    wait $pid; rc=$?
    [ -f $CD/started_at_$L ] && break
    tries=$((tries+1)); echo "$(stamp) leg $L not started (exit $rc, refused before the start): try $tries of $RETRIES"
    [ $tries -ge $RETRIES ] && halt "leg $L was never started after $RETRIES tries" NOT_STARTED_$L
    sleep $RSLEEP
  done
  if [ $rc -eq 124 ]; then
    for q in $(pgrep -u "$(id -u)" -x febio4); do [ "$(readlink /proc/$q/cwd 2>/dev/null)" = "$PWD/$CD/w_$L" ] && kill $q; done
    date '+%F %T' > $CD/TIME_CAP_$L; echo "$(stamp) leg $L stopped at its time cap ($CAP s)"
  fi
  echo "$(stamp) leg $L ended (exit $rc): $([ -f $CD/resources_$L.json ] && tr -d '\n ' < $CD/resources_$L.json | cut -c1-220 || echo 'no end record')"
  e=$(python3 -c "import json, sys; e = json.load(open(sys.argv[1])).get('exit'); print(-e if isinstance(e, int) and e < 0 else '')" $CD/resources_$L.json 2>/dev/null)
  if [ -n "$e" ]; then
    o1=$(oomk)
    echo "FEBio of leg $L was ended by signal $e while the lane was alive (out-of-memory kills of the account, before the start -> after the end: ${o0:-not readable} -> ${o1:-not readable}). Registered rule: the leg ended by itself; it is NOT started again ($(date '+%F %T'))" > $CD/ALERT_KILLED_$L
    echo "$(stamp) ALERT KILLED_$L: FEBio of leg $L was ended by signal $e (out-of-memory kills of the account ${o0:-?} -> ${o1:-?}); counted as an end by itself, not started again"
  fi
  [ -f $CD/resources_$L.json ]
}

use=""
for L in S3 S3{b..z}; do
  if [ -f $CD/started_at_$L ] && ! orphan $L > /dev/null && python3 $EVO/ops/cyc24_outside.py valid $CD $L > /dev/null 2>&1; then continue; fi   # amendment 6 of CYC24, taken over by amendment 1 here
  if [ -f $CD/resources_$L.json ]; then use=$L; break; fi
  if [ -f $CD/started_at_$L ]; then
    q=$(orphan $L) && halt "leg $L has no end record and a FEBio process ($q) still runs in its folder: nothing started, nothing stopped" ORPHAN_$L
    [ -f $CD/TIME_CAP_$L ] && fin "leg $L was cut at its time cap and has no end record"
    [ -f $CD/ENDED_NO_RECORD_$L ] && fin "leg $L ended without an end record while the lane was alive"
    halt "leg $L was started and has no end record, no time-cap marker and no process: a stop from outside needs its record (ops/cyc24_outside.py) before a further start" NO_OUTSIDE_RECORD_$L
  fi
  if run_leg $L; then use=$L; break; fi
  q=$(orphan $L) && halt "the launcher of leg $L ended and a FEBio process ($q) still runs in its folder: nothing started, nothing stopped" ORPHAN_$L
  [ -f $CD/TIME_CAP_$L ] || date '+%F %T' > $CD/ENDED_NO_RECORD_$L
  fin "leg $L ended without an end record ($([ -f $CD/TIME_CAP_$L ] && echo 'time cap' || echo 'launcher end'))"
done
[ -n "$use" ] || fin "every leg name is used up: no further start"
if $READ --gate $use $RARG > $CD/gate_$use.log 2>&1; then fin "cycles 17 to 24 computed (leg $use) with a gated end"
else fin "leg $use has no gated end (see $CD/gate_$use.json)"; fi
