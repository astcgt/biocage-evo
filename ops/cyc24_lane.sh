#!/bin/bash
# CYC24 lane = the segment autopilot of ONE design (pre-registration results/method/e10/CYC24_PREREGISTRATION.md; PI pending item 82, option 甲二).
# Case built by ops/cyc24_build.py: platform human_study/al_v2/pilot_cyc24G/<p>. Three segments of 8 cycles, one after the other, with no
# session needed in between:   S1 (cycles 1-8) -> gate -> hand-over 1 -> S2 (cycles 9-16) -> gate -> hand-over 2 -> S3 (cycles 17-24) -> gate.
# Before each start: free disk space (a segment writes about 142 GB), h24 preflight of the case, the pre-start check of ops/cyc24_read.py
#   (leg input and hand-over file are the recorded ones; binary, library and solver plug-in are those of the stored run A), a card, the
#   placeholder of this lane running in the shared scheduler, the 32-core quota (wait_quota.sh).
# Card: a card with no compute process first (the card of the segment before, then 5 4 1 6), otherwise utilisation <= 25 % and < 20 GB in
#   use; never GPU 0 or GPU 2; never the card the other CYC24 lane holds. Kept in <platform>/human_study/al_v2/gap_1208/cyc24_gpu_<p>.
#   Changed 2027-01-01 under amendment 5, point 4 (no lane was running): GPU 3 is out of the order (reported faulty since 2026-12-30), and a card
#   query that fails, or gives no answer within 60 s, never makes a card "idle" or "light" (before, an empty answer of a failed query read as
#   "no process"). With no card that answers, the lane waits. Tests: platform tests/property/test_x28_card_pick.py.
#   The choice is made under the lock that ALL biocage lanes share (human_study/al_v2/gap_1208/card_pick.lock): the lane holds it from the
#   choice until it sees its own FEBio process on that card in nvidia-smi, at most 180 s, so two lanes cannot take one free card.
# After each end: the mechanism gate of ops/cyc24_read.py --gate (leg records and the C3 rotation log; the cage translation is NOT read here).
#   A gated end -> the checkpoint is copied to <case>/handover_S<k>.dmp, the file the next segment starts from.
#   Then (pre-launch amendment 2026-12-26) the plot file of the segment's leg folders, w_<leg>/case.xplt, is MOVED to the archive
#   (NAS, <archive>/pilot_cyc24G/<p>/w_<leg>/case.xplt; copy, sha256 of both sides equal, then a link left in its place; record ARCHIVED_<leg>.json).
#   Never the hand-over file, never a checkpoint, never a log file. Not moved (cap of the archive, copy error, sha256 differs) -> marker
#   ARCHIVE_NOT_DONE_<leg>; the lane goes on, and the next segment starts only when the free-space rule holds. The archive never stops a segment.
#   A leg whose end record carries a signal exit (FEBio killed while the lane lived, e.g. out of memory) gets the marker ALERT_KILLED_<leg>;
#   the rule is unchanged: such a leg ended by itself and is not started again.
# ONE start per leg (ops/relay_run.py refuses a second one). Time cap 72 h per leg (marker TIME_CAP_<leg>).
# Amendment 6 (2027-01-02): a stop from OUTSIDE (machine restart, card or driver fault, card memory taken by another job) uses up no start. Such a
#   leg needs a valid record OUTSIDE_<leg>.json (ops/cyc24_outside.py, which also puts the hold file back); the lane then starts the next leg
#   S<k>b, S<k>c ... from the same file. A started leg without end record, cap marker, process or record stops the lane (ALERT). A leg that
#   ended by itself (error end, cap, gate not met) and has no such record is never started again.
# Last line of the log:  CYC24 LANE DONE <p>: <how>      the design is ready for the read (three gated segments, or an end the rules cover)
#                        CYC24 LANE STOPPED <p>: <why>   an ALERT_<name> file is in the case folder; a person is needed; the lane may be started again
# usage: bash ops/cyc24_start.sh        (it starts: tmux new-session -d -s biocage_cyc24_<p> "cd <evo> && bash ops/cyc24_lane.sh <p>")
# log: platform human_study/al_v2/gap_1208/lane_cyc24_<p>.log
# Walk on stand-ins (no FEBio, never in the platform tree): CYC24_DRY=1 CYC24_ROOT=<scratch tree> CYC24_RUN='<stand-in for relay_run.py>'
#   [CYC24_CAP=<s>] [CYC24_RETRIES=<n>] [CYC24_LOCK_S=<s>] [CYC24_NAS_CAP_GB=<n>]; it skips the card rule (nvidia-smi), the placeholder, the
#   quota, the disk and the h24 check; the card lock and the archive step run, on <scratch tree>/.../card_pick.lock and <scratch tree>/archive_standin.
EVO="$(dirname "$(readlink -f "$0")")/.."; EVO="$(readlink -f "$EVO")"
REAL=/raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026
p=$1; case "$p" in p094) other=p110;; p110) other=p094;; *) echo "usage: cyc24_lane.sh <p094|p110>"; exit 2;; esac
ROOT=$REAL; RUN="python3 $EVO/ops/relay_run.py"; CAP=$(( 72 * 3600 )); RETRIES=36; RSLEEP=600; POLL=60; DRY=""; RARG=""
if [ "${CYC24_DRY:-}" = 1 ]; then
  ROOT=$(readlink -f "${CYC24_ROOT:?CYC24_DRY needs CYC24_ROOT}"); [ "$ROOT" = "$REAL" ] && { echo "CYC24_DRY needs a root that is not the platform repository"; exit 2; }
  DRY=1; RUN=${CYC24_RUN:?CYC24_DRY needs CYC24_RUN}; CAP=${CYC24_CAP:-$CAP}; RETRIES=${CYC24_RETRIES:-2}; RSLEEP=1; POLL=1; RARG=$ROOT
fi
cd "$ROOT" || exit 1
NAS=/mnt/jp/alz.ee09; ARC=$NAS/biocage_simulation_test_oct2026/human_study/al_v2_segments; NAS_CAP_GB=3000; LOCK_S=180
[ -n "$DRY" ] && { ARC=$ROOT/archive_standin; NAS=$ARC; NAS_CAP_GB=${CYC24_NAS_CAP_GB:-3000}; LOCK_S=${CYC24_LOCK_S:-180}; mkdir -p $ARC; }
A=human_study/al_v2; G=$A/gap_1208; CD=$A/pilot_cyc24G/$p; C=6; S=biocage_cyc24_$p; NEED_GB=200; READ="python3 $EVO/ops/cyc24_read.py"
LOCK=$G/card_pick.lock      # shared by all biocage lanes: the same path in every lane program
exec >> $G/lane_cyc24_$p.log 2>&1
stamp() { date '+%m-%d %H:%M'; }
fin()  { echo "$(stamp) CYC24 LANE DONE $p: $1"; exit 0; }
halt() { [ -d $CD ] && echo "$1 ($(date '+%F %T'))" > $CD/ALERT_$2; echo "$(stamp) ALERT $2: $1"; echo "$(stamp) CYC24 LANE STOPPED $p: $1"; exit 0; }
grep -q "CYC24 LANE DONE $p" $G/lane_cyc24_$p.log 2>/dev/null && { echo "$(stamp) lane called again after its done line: nothing started"; exit 0; }
[ -f $CD/relay_legs.json ] || halt "the case is not built (ops/cyc24_build.py): nothing run" NOT_BUILT
[ -f "$EVO/results/method/e10/cyc24.json" ] && [ -z "$DRY" ] && halt "the study was read (results/method/e10/cyc24.json): nothing run" READ_EXISTS
[ -z "$DRY" ] && ! tmux has-session -t "=$S" 2>/dev/null && halt "the lane is not inside tmux session $S (its placeholder lives with that session): start it with ops/cyc24_start.sh" NO_SESSION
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
  k=$(cat $G/cyc24_gpu_$p 2>/dev/null); case "$k" in 5|4|1|6) ;; *) k="";; esac
  for c in $k 5 4 1 6; do held $c && continue; idle $c && { how="$c idle"; break; }; done
  [ -z "$how" ] && for c in $k 5 4 1 6; do held $c && continue; light $c && { how="$c light"; break; }; done
  [ -n "$how" ] && [ "${1:-}" = write ] && echo ${how% *} > $G/cyc24_gpu_$p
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
disk() {   # a segment writes about 142 GB; with the other lane inside a leg, its remaining growth is kept free too
  [ -n "$DRY" ] && return 0
  local f need l
  while :; do
    need=$NEED_GB; for l in S{1,2,3}{,{b..z}}; do [ -f $A/pilot_cyc24G/$other/started_at_$l ] && [ ! -f $A/pilot_cyc24G/$other/resources_$l.json ] && [ ! -f $A/pilot_cyc24G/$other/INTERRUPTED_$l ] && [ ! -f $A/pilot_cyc24G/$other/TIME_CAP_$l ] && need=$((NEED_GB+150)); done
    f=$(df -BG --output=avail $A | tail -1 | tr -dc 0-9)
    [ "${f:-0}" -ge $need ] && { rm -f $CD/WAIT_DISK; return 0; }
    [ -f $CD/WAIT_DISK ] || { echo "$(stamp) free space $f GB is under $need GB: the segment WAITS (move the plot files of ended segments to the archive)"; date '+%F %T' > $CD/WAIT_DISK; }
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
    $READ --prestart $p $L $RARG > $CD/prestart_$L.log 2>&1 || halt "the pre-start check of leg $L did not pass (see $CD/prestart_$L.json): not started" PRESTART_$L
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
archive() {   # archive <k>: the plot file(s) of the legs of gated segment k -> the archive, a link left behind. It never stops the lane.
  local k=$1 L f d used size s1 s2 b why
  for L in S$k S${k}{b..z}; do
    f=$CD/w_$L/case.xplt; d=$ARC/pilot_cyc24G/$p/w_$L; why=""
    [ -f $f ] && [ ! -L $f ] || continue
    orphan $L > /dev/null && { echo "$(stamp) leg $L: a FEBio process runs in its folder: plot file not moved"; continue; }
    used=$(timeout 900 du -s --block-size=1G $NAS 2>/dev/null | cut -f1); size=$(du --block-size=1G $f | cut -f1)
    case "$used" in ''|*[!0-9]*) why="the usage of the archive could not be measured";; *) [ $((used + size)) -gt $NAS_CAP_GB ] && why="archive usage $used GB + $size GB would exceed the cap of $NAS_CAP_GB GB";; esac
    [ -z "$why" ] && { mkdir -p $d 2>/dev/null && timeout 14400 rsync -a --partial $f $d/ > /dev/null 2>&1 || why="the copy to the archive failed"; }
    if [ -z "$why" ]; then
      s1=$(sha256sum $f | cut -d' ' -f1); s2=$(timeout 14400 sha256sum $d/case.xplt 2>/dev/null | cut -d' ' -f1)
      [ -n "$s1" ] && [ "$s1" = "$s2" ] || why="the archive copy differs from the plot file (sha256)"
    fi
    if [ -z "$why" ]; then
      b=$(stat -c %s $f)
      if mv $f $f.moved && ln -s $d/case.xplt $f; then
        rm -f $f.moved $CD/ARCHIVE_NOT_DONE_$L
        printf '{"leg": "%s", "file": "w_%s/case.xplt", "to": "%s", "sha256": "%s", "bytes": %s, "time": "%s"}\n' $L $L $d/case.xplt $s1 $b "$(date '+%F %T')" > $CD/ARCHIVED_$L.json
        echo "$(stamp) leg $L: plot file moved to the archive ($size GB, sha256 ${s1:0:16}), link left"
      else
        [ -e $f.moved ] && { rm -f $f; mv $f.moved $f; }; why="the link in place of the plot file could not be made (plot file kept)"
      fi
    fi
    [ -n "$why" ] && { echo "$why ($(date '+%F %T'))" > $CD/ARCHIVE_NOT_DONE_$L; echo "$(stamp) leg $L: plot file NOT moved to the archive: $why; the lane goes on under the free-space rule"; }
  done
  return 0
}

for k in 1 2 3; do
  use=""
  for L in S$k S${k}{b..z}; do
    if [ -f $CD/started_at_$L ] && ! orphan $L > /dev/null && python3 $EVO/ops/cyc24_outside.py valid $CD $L > /dev/null 2>&1; then continue; fi   # amendment 6: a recorded stop from outside uses up no start
    if [ -f $CD/resources_$L.json ]; then use=$L; break; fi
    if [ -f $CD/started_at_$L ]; then
      q=$(orphan $L) && halt "leg $L has no end record and a FEBio process ($q) still runs in its folder: nothing started, nothing stopped" ORPHAN_$L
      [ -f $CD/TIME_CAP_$L ] && fin "segment $k (leg $L) was cut at its time cap and has no end record: later segments not run"
      [ -f $CD/ENDED_NO_RECORD_$L ] && fin "segment $k (leg $L) ended without an end record while the lane was alive: later segments not run"
      halt "leg $L was started and has no end record, no time-cap marker and no process: a stop from outside needs its record (ops/cyc24_outside.py, amendment 6) before a further start" NO_OUTSIDE_RECORD_$L
    fi
    if run_leg $L; then use=$L; break; fi
    q=$(orphan $L) && halt "the launcher of leg $L ended and a FEBio process ($q) still runs in its folder: nothing started, nothing stopped" ORPHAN_$L
    [ -f $CD/TIME_CAP_$L ] || date '+%F %T' > $CD/ENDED_NO_RECORD_$L
    fin "segment $k (leg $L) ended without an end record ($([ -f $CD/TIME_CAP_$L ] && echo 'time cap' || echo 'launcher end')): later segments not run"
  done
  [ -n "$use" ] || fin "segment $k: every leg name is used up: no further start"
  if $READ --gate $p $use $RARG > $CD/gate_$use.log 2>&1; then echo "$(stamp) segment $k (leg $use): gated end"
  else fin "segment $k (leg $use) has no gated end (see $CD/gate_$use.json): later segments not run"; fi
  [ $k -lt 3 ] && handover $k $use
  archive $k
done
fin "three segments computed, each with a gated end"
