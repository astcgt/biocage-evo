#!/bin/bash
# CYC24 lane = the segment autopilot of ONE design (pre-registration results/method/e10/CYC24_PREREGISTRATION.md; PI pending item 82, option 甲二).
# Case built by ops/cyc24_build.py: platform human_study/al_v2/pilot_cyc24G/<p>. Three segments of 8 cycles, one after the other, with no
# session needed in between:   S1 (cycles 1-8) -> gate -> hand-over 1 -> S2 (cycles 9-16) -> gate -> hand-over 2 -> S3 (cycles 17-24) -> gate.
# Before each start: free disk space (a segment writes about 142 GB), h24 preflight of the case, the pre-start check of ops/cyc24_read.py
#   (leg input and hand-over file are the recorded ones; binary, library and solver plug-in are those of the stored run A), a card, the
#   placeholder of this lane running in the shared scheduler, the 32-core quota (wait_quota.sh).
# Card: a card with no compute process first (the card of the segment before, then 3 5 4 1 6), otherwise utilisation <= 25 % and < 20 GB in
#   use; never GPU 0 or GPU 2; never the card the other CYC24 lane holds. Kept in <platform>/human_study/al_v2/gap_1208/cyc24_gpu_<p>.
# After each end: the mechanism gate of ops/cyc24_read.py --gate (leg records and the C3 rotation log; the cage translation is NOT read here).
#   A gated end -> the checkpoint is copied to <case>/handover_S<k>.dmp, the file the next segment starts from.
# ONE start per leg (ops/relay_run.py refuses a second one). Time cap 72 h per leg (marker TIME_CAP_<leg>).
# A leg that was started and has no end record, no time-cap marker and no FEBio process was stopped from OUTSIDE (machine restart, account
#   stop: this lane died with it). Marker INTERRUPTED_<leg>; the segment gets ONE further start from the same file, as leg S<k>b. A second
#   stop from outside ends the lane. A leg that ended by itself (error end, cap, gate not met) is never started again.
# Last line of the log:  CYC24 LANE DONE <p>: <how>      the design is ready for the read (three gated segments, or an end the rules cover)
#                        CYC24 LANE STOPPED <p>: <why>   an ALERT_<name> file is in the case folder; a person is needed; the lane may be started again
# usage: bash ops/cyc24_start.sh        (it starts: tmux new-session -d -s biocage_cyc24_<p> "cd <evo> && bash ops/cyc24_lane.sh <p>")
# log: platform human_study/al_v2/gap_1208/lane_cyc24_<p>.log
# Walk on stand-ins (no FEBio, never in the platform tree): CYC24_DRY=1 CYC24_ROOT=<scratch tree> CYC24_RUN='<stand-in for relay_run.py>'
#   [CYC24_CAP=<s>] [CYC24_RETRIES=<n>]; it skips the card, the placeholder, the quota, the disk and the h24 check.
EVO="$(dirname "$(readlink -f "$0")")/.."; EVO="$(readlink -f "$EVO")"
REAL=/raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026
p=$1; case "$p" in p094) other=p110;; p110) other=p094;; *) echo "usage: cyc24_lane.sh <p094|p110>"; exit 2;; esac
ROOT=$REAL; RUN="python3 $EVO/ops/relay_run.py"; CAP=$(( 72 * 3600 )); RETRIES=36; RSLEEP=600; POLL=60; DRY=""; RARG=""
if [ "${CYC24_DRY:-}" = 1 ]; then
  ROOT=$(readlink -f "${CYC24_ROOT:?CYC24_DRY needs CYC24_ROOT}"); [ "$ROOT" = "$REAL" ] && { echo "CYC24_DRY needs a root that is not the platform repository"; exit 2; }
  DRY=1; RUN=${CYC24_RUN:?CYC24_DRY needs CYC24_RUN}; CAP=${CYC24_CAP:-$CAP}; RETRIES=${CYC24_RETRIES:-2}; RSLEEP=1; POLL=1; RARG=$ROOT
fi
cd "$ROOT" || exit 1
A=human_study/al_v2; G=$A/gap_1208; CD=$A/pilot_cyc24G/$p; C=6; S=biocage_cyc24_$p; NEED_GB=200; READ="python3 $EVO/ops/cyc24_read.py"
exec >> $G/lane_cyc24_$p.log 2>&1
stamp() { date '+%m-%d %H:%M'; }
fin()  { echo "$(stamp) CYC24 LANE DONE $p: $1"; exit 0; }
halt() { [ -d $CD ] && echo "$1 ($(date '+%F %T'))" > $CD/ALERT_$2; echo "$(stamp) ALERT $2: $1"; echo "$(stamp) CYC24 LANE STOPPED $p: $1"; exit 0; }
grep -q "CYC24 LANE DONE $p" $G/lane_cyc24_$p.log 2>/dev/null && { echo "$(stamp) lane called again after its done line: nothing started"; exit 0; }
[ -f $CD/relay_legs.json ] || halt "the case is not built (ops/cyc24_build.py): nothing run" NOT_BUILT
[ -f "$EVO/results/method/e10/cyc24.json" ] && [ -z "$DRY" ] && halt "the study was read (results/method/e10/cyc24.json): nothing run" READ_EXISTS
[ -z "$DRY" ] && ! tmux has-session -t "=$S" 2>/dev/null && halt "the lane is not inside tmux session $S (its placeholder lives with that session): start it with ops/cyc24_start.sh" NO_SESSION
echo "$(stamp) lane start (process $$)"

idle()  { [ -z "$(nvidia-smi -i $1 --query-compute-apps=pid --format=csv,noheader 2>/dev/null)" ]; }
light() { local u m; read u m <<< "$(nvidia-smi -i $1 --query-gpu=utilization.gpu,memory.used --format=csv,noheader,nounits 2>/dev/null | tr -d ',')"; [ "${u:-100}" -le 25 ] && [ "${m:-99999}" -lt 20000 ]; }
held()  { [ "$(cat $G/cyc24_gpu_$other 2>/dev/null)" = "$1" ] && ! grep -q "CYC24 LANE DONE $other\|CYC24 LANE STOPPED $other" $G/lane_cyc24_$other.log 2>/dev/null; }
pick() {   # prints "<card> <idle|light>" or nothing; the choice is written to the card file under a lock, so the two lanes never choose one card
  local c k how=""
  [ -n "$DRY" ] && { echo "9 idle"; return; }
  k=$(cat $G/cyc24_gpu_$p 2>/dev/null); case "$k" in 3|5|4|1|6) ;; *) k="";; esac
  exec 8> $G/cyc24_pick.lock; flock 8
  for c in $k 3 5 4 1 6; do held $c && continue; idle $c && { how="$c idle"; break; }; done
  [ -z "$how" ] && for c in $k 3 5 4 1 6; do held $c && continue; light $c && { how="$c light"; break; }; done
  [ -n "$how" ] && echo ${how% *} > $G/cyc24_gpu_$p
  flock -u 8; echo $how
}
hold() {   # the placeholder of this lane in the shared scheduler; a leg starts only when it is running
  [ -n "$DRY" ] && return 0
  gpusched status 2>/dev/null | grep -q "hold_$S " || ( gpusched add --res cpu --threads $C --ram 64 --project biocage --name hold_$S --cmd "bash scripts/5_compute/gpusched_hold.sh $S" > /dev/null 2>&1 )
  local n=0
  until gpusched status 2>/dev/null | grep "hold_$S " | grep -q "存活"; do n=$((n+1)); [ $n -eq 1 ] && echo "$(stamp) waiting for the placeholder hold_$S in the shared scheduler"; sleep 20; done
}
disk() {   # a segment writes about 142 GB; with the other lane inside a leg, its remaining growth is kept free too
  [ -n "$DRY" ] && return 0
  local f need l
  while :; do
    need=$NEED_GB; for l in S1 S1b S2 S2b S3 S3b; do [ -f $A/pilot_cyc24G/$other/started_at_$l ] && [ ! -f $A/pilot_cyc24G/$other/resources_$l.json ] && [ ! -f $A/pilot_cyc24G/$other/INTERRUPTED_$l ] && [ ! -f $A/pilot_cyc24G/$other/TIME_CAP_$l ] && need=$((NEED_GB+150)); done
    f=$(df -BG --output=avail $A | tail -1 | tr -dc 0-9)
    [ "${f:-0}" -ge $need ] && { rm -f $CD/WAIT_DISK; return 0; }
    [ -f $CD/WAIT_DISK ] || { echo "$(stamp) free space $f GB is under $need GB: the segment WAITS (move the plot files of ended segments to the archive)"; date '+%F %T' > $CD/WAIT_DISK; }
    sleep 600
  done
}
pre() { [ -n "$DRY" ] && return 0; python3 -c "import sys; sys.path.insert(0, 'scripts/5_compute'); import h24_preflight as h; sys.exit(0 if (h.valid('$CD') or h.check('$CD')['ok']) else 1)"; }
orphan() { local q; for q in $(pgrep -u "$(id -u)" -x febio4); do [ "$(readlink /proc/$q/cwd 2>/dev/null)" = "$PWD/$CD/w_$1" ] && { echo $q; return 0; }; done; return 1; }
run_leg() {   # run_leg <leg>: 0 = the leg has an end record; 1 = it was started and has none (cap or launcher end); the lane stops when it never starts
  local L=$1 rc tries=0 g how n waited=""
  while :; do
    disk
    pre || halt "the h24 preflight of $CD does not pass: leg $L not started" PREFLIGHT_$L
    $READ --prestart $p $L $RARG > $CD/prestart_$L.log 2>&1 || halt "the pre-start check of leg $L did not pass (see $CD/prestart_$L.json): not started" PRESTART_$L
    while :; do read g how <<< "$(pick)"; [ -n "$g" ] && break; [ -z "$waited" ] && { echo "$(stamp) leg $L: no card meets the rule, waiting"; waited=1; }; sleep $POLL; done
    hold
    [ -z "$DRY" ] && bash scripts/5_compute/wait_quota.sh $C
    if [ -z "$DRY" ] && ! idle $g && ! light $g; then echo "$(stamp) leg $L: card $g was taken while the lane waited, choosing again"; sleep $POLL; continue; fi
    n=0; [ -z "$DRY" ] && n=$(nvidia-smi -i $g --query-compute-apps=pid --format=csv,noheader 2>/dev/null | grep -c .)
    echo "$(stamp) leg $L start on GPU $g ($how at the choice; compute processes on the card now: $n)"
    timeout -s TERM $CAP $RUN $CD $g $C $L; rc=$?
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
  [ -f $CD/resources_$L.json ]
}
handover() {   # handover <k> <leg>: the gated checkpoint under the fixed name the next segment starts from
  local k=$1 L=$2 H=$CD/handover_S$1.dmp s
  s=$(sha256sum $CD/w_$L/leg_end.dmp | cut -d' ' -f1)
  if [ -f $H ]; then
    [ "$(sha256sum $H | cut -d' ' -f1)" = "$s" ] && grep -q "\"from_leg\": \"$L\"" $CD/handover_S$k.json 2>/dev/null || halt "the hand-over file of segment $k is not the checkpoint of leg $L" HANDOVER_S$k
    return 0
  fi
  cp $CD/w_$L/leg_end.dmp $H.tmp && mv $H.tmp $H
  [ "$(sha256sum $H | cut -d' ' -f1)" = "$s" ] || halt "the copy of the checkpoint of leg $L differs from its source" HANDOVER_S$k
  printf '{"segment": %d, "from_leg": "%s", "sha256": "%s", "bytes": %d, "time": "%s"}\n' $k $L $s $(stat -c %s $H) "$(date '+%F %T')" > $CD/handover_S$k.json
  echo "$(stamp) hand-over $k: checkpoint of leg $L copied to handover_S$k.dmp (sha256 ${s:0:16})"
}

for k in 1 2 3; do
  use=""
  for L in S$k S${k}b; do
    if [ -f $CD/resources_$L.json ]; then use=$L; break; fi
    if [ -f $CD/started_at_$L ]; then
      q=$(orphan $L) && halt "leg $L has no end record and a FEBio process ($q) still runs in its folder: nothing started, nothing stopped" ORPHAN_$L
      [ -f $CD/TIME_CAP_$L ] && fin "segment $k (leg $L) was cut at its time cap and has no end record: later segments not run"
      [ -f $CD/ENDED_NO_RECORD_$L ] && fin "segment $k (leg $L) ended without an end record while the lane was alive: later segments not run"
      [ -f $CD/INTERRUPTED_$L ] || { date '+%F %T' > $CD/INTERRUPTED_$L; echo "$(stamp) leg $L was started and has no end record, no time-cap marker and no process: stopped from outside, NOT started again"; }
      continue
    fi
    if run_leg $L; then use=$L; break; fi
    q=$(orphan $L) && halt "the launcher of leg $L ended and a FEBio process ($q) still runs in its folder: nothing started, nothing stopped" ORPHAN_$L
    [ -f $CD/TIME_CAP_$L ] || date '+%F %T' > $CD/ENDED_NO_RECORD_$L
    fin "segment $k (leg $L) ended without an end record ($([ -f $CD/TIME_CAP_$L ] && echo 'time cap' || echo 'launcher end')): later segments not run"
  done
  [ -n "$use" ] || fin "segment $k: both starts (S$k, S${k}b) were stopped from outside: no further start"
  if $READ --gate $p $use $RARG > $CD/gate_$use.log 2>&1; then echo "$(stamp) segment $k (leg $use): gated end"
  else fin "segment $k (leg $use) has no gated end (see $CD/gate_$use.json): later segments not run"; fi
  [ $k -lt 3 ] && handover $k $use
done
fin "three segments computed, each with a gated end"
