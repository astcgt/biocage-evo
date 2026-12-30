#!/bin/bash
# CYC24, amendment 5 (2026-12-31) of results/method/e10/CYC24_PREREGISTRATION.md: ONE deliberate stop of leg S3 of p094, so that the one further
# start the registration allows (leg S3b) is kept for a machine whose GPU driver works again.
# Why: since 2026-12-30 14:53 the GPU driver of the machine is faulty and the solver of leg S3 runs at a few percent of its speed. Left alone the
# leg meets its 72 h cap, and a leg cut at its cap is never started again (the design then has no 24-cycle answer for a reason of the machine).
# RULE (one look every POLL seconds; reads /proc and files only: no card query):
#   nothing is stopped while the leg can still reach its end before its cap at 1.25 times the fastest speed any segment of this study had
#   (p094 S1: 16.0 time units in 38.484 h -> 0.5198 units per hour):   (51.5 - t_now) / 0.5198 h  <=  time left to the cap.
#   The first look at which that no longer holds, the leg is stopped in this ORDER (walked on stand-ins; another order voids the leg):
#     1. the ARVAR2 starter session (it would write an alert when the lane session is gone without a done line; it is started again by hand)
#     2. the lane (its tmux session); then the line "CYC24 LANE STOPPED p094: ..." is added to the lane log, so that ops/resume_all.sh and
#        the foreman pass do not start the lane again by themselves (they leave a lane whose last line is STOPPED to a person)
#     3. the launcher ops/relay_run.py, with signal 9, so that it cannot write an end record; then its timeout
#     4. the solver (signal 15; signal 9 after GRACE seconds)
#   A step that cannot be confirmed (a process that should be gone still lives, the process chain is not the expected one, an end record
#   appeared) ends the program with an ALERT line BEFORE the solver is touched. An ALERT also goes to .../gap_1208/cyc24_pause_p094.alert
#   (the event watcher scripts/5_compute/lane_events.sh has a line for that file). The chain is also checked when the watch starts.
# It starts NOTHING. The lane is started again by a person with "bash ops/cyc24_start.sh", only after the cards answer again (amendment 5,
#   point 4); the lane then marks INTERRUPTED_S3 and starts leg S3b by its own rule.
# It ends without any stop when: the leg has an end record, a time-cap marker or an INTERRUPTED marker; or no solver runs in the leg folder
#   (a machine restart came first: the lane's own rule covers that).
# usage: tmux new-session -d -s biocage_cyc24_p094_pause "bash <evo>/ops/cyc24_pause_leg.sh wait"
#        bash ops/cyc24_pause_leg.sh status      the numbers of the rule now; stops nothing
# log:   platform human_study/al_v2/gap_1208/cyc24_pause_p094.log ; record of the stop: .../gap_1208/cyc24_p094_S3_freeze_1230/operator_stop_S3.json
# Walk on stand-ins (never in the platform tree): PAUSE_ROOT=<scratch tree> PAUSE_SESSION=<tmux session of the stand-in lane>
#   PAUSE_STARTER=<a stand-in session> [PAUSE_CAP_AT=<epoch seconds>] [PAUSE_POLL=<s>] [PAUSE_GRACE=<s>] [PAUSE_LAUNCHER=<text in the launcher's command>]
set -u
EVO="$(dirname "$(readlink -f "$0")")/.."; EVO="$(readlink -f "$EVO")"
REAL=/raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026
p=p094; L=S3; T_END=51.5; SPEED=0.5198; CAP_S=259200
mode=${1:-}; case "$mode" in wait|status) ;; *) echo "usage: cyc24_pause_leg.sh <wait|status>"; exit 2;; esac
if [ -n "${PAUSE_ROOT:-}" ]; then
  ROOT=$(readlink -f "$PAUSE_ROOT"); [ "$ROOT" = "$REAL" ] && { echo "PAUSE_ROOT must not be the platform repository"; exit 2; }
  S=${PAUSE_SESSION:?PAUSE_ROOT needs PAUSE_SESSION}; ST=${PAUSE_STARTER:?PAUSE_ROOT needs PAUSE_STARTER}
  POLL=${PAUSE_POLL:-2}; GRACE=${PAUSE_GRACE:-5}; LAUNCHER=${PAUSE_LAUNCHER:-standin_run.py}; CAP_AT=${PAUSE_CAP_AT:-}
else
  for v in PAUSE_SESSION PAUSE_STARTER PAUSE_CAP_AT PAUSE_POLL PAUSE_GRACE PAUSE_LAUNCHER; do [ -n "${!v:-}" ] && { echo "$v is a stand-in option: it needs PAUSE_ROOT"; exit 2; }; done
  ROOT=$REAL; S=biocage_cyc24_$p; ST=biocage_arvar2_start; POLL=300; GRACE=600; LAUNCHER=relay_run.py; CAP_AT=""
fi
A=$ROOT/human_study/al_v2; G=$A/gap_1208; CD=$A/pilot_cyc24G/$p; WD=$(readlink -f "$CD/w_$L"); LANELOG=$G/lane_cyc24_$p.log
LOG=$G/cyc24_pause_$p.log; RECDIR=$G/cyc24_p094_S3_freeze_1230; REC=$RECDIR/operator_stop_S3.json
stamp() { date '+%F %T'; }
say()  { echo "$(stamp) $*" | tee -a "$LOG"; }
fin()  { say "CYC24 PAUSE ENDED $p $L, nothing stopped: $*"; exit 0; }
alert(){ say "ALERT CYC24 PAUSE $p $L: $*"; echo "$(stamp) $*" >> "$G/cyc24_pause_$p.alert"; exit 1; }
alive(){ [ -d /proc/$1 ]; }
gone() { local q=$1 n=${2:-20} i; for i in $(seq 1 $n); do alive $q || return 0; sleep 1; done; ! alive $q; }   # gone <pid> [<seconds>]
ppid_of() { awk '{print $4}' /proc/$1/stat 2>/dev/null; }      # the command name of these processes holds no blank and no bracket
solver() { local q; for q in $(pgrep -u "$(id -u)" -x febio4); do [ "$(readlink /proc/$q/cwd 2>/dev/null)" = "$WD" ] && { echo $q; return 0; }; done; return 1; }
numbers() {   # prints "<t_now> <hours left to the cap> <hours the leg needs at the rule's speed>"; non-zero when a number cannot be read
  python3 - "$WD/case.log" "$CD/started_at_$L" "$T_END" "$SPEED" "$CAP_S" "$CAP_AT" <<'EOF'
import re, sys, os, time
log, started, t_end, speed, cap_s, cap_at = sys.argv[1:7]
with open(log, 'rb') as fh:
    fh.seek(max(0, os.path.getsize(log) - 400000)); txt = fh.read().decode(errors='ignore')
ts = [float(v) for v in re.findall(r'beginning time step\s+\d+\s*:\s*([0-9.eE+-]+)', txt)]
if not ts: sys.exit(1)
t = max(ts); cap = float(cap_at) if cap_at else float(open(started).read()) + float(cap_s)
print('%.4f %.3f %.3f' % (t, (cap - time.time()) / 3600.0, (float(t_end) - t) / float(speed)))
EOF
}
chain() {   # chain <solver pid>: sets rp tp lp lane_alive; prints the reason and returns 1 when the chain is not  lane -> timeout -> launcher -> solver
  rp=$(ppid_of $1); tp=$(ppid_of ${rp:-0}); lp=$(ppid_of ${tp:-0}); lane_alive=""
  tr '\0' ' ' < /proc/${rp:-0}/cmdline 2>/dev/null | grep -q "$LAUNCHER.* $L\( \|$\)" || { echo "the parent ($rp) of the solver ($1) is not the launcher of leg $L"; return 1; }
  [ "$(cat /proc/${tp:-0}/comm 2>/dev/null)" = timeout ] || { echo "the parent ($tp) of the launcher is not timeout"; return 1; }
  tr '\0' ' ' < /proc/${lp:-0}/cmdline 2>/dev/null | grep -q "cyc24_lane.sh $p" && lane_alive=1
  [ -z "$lane_alive" ] && tmux has-session -t "=$S" 2>/dev/null && { echo "session $S lives but the grandparent ($lp) of the launcher is not the lane"; return 1; }
  return 0
}
[ -d "$CD" ] && [ -d "$WD" ] || { echo "$CD or its leg folder w_$L does not exist"; exit 1; }
if [ "$mode" = status ]; then
  q=$(solver) && echo "solver process $q in w_$L (state $(awk '{print $3}' /proc/$q/stat))" || echo "no solver process in w_$L"
  [ -n "$q" ] && { why=$(chain $q) && { chain $q; echo "process chain as expected: lane ${lp} ($([ -n "$lane_alive" ] && echo alive || echo 'not alive')) -> timeout $tp -> launcher $rp -> solver $q"; } || echo "PROCESS CHAIN NOT AS EXPECTED: $why (the program would stop nothing)"; }
  n=$(numbers) && { read t left need <<< "$n"; echo "t $t of $T_END; the leg needs $need h at $SPEED units per hour; $left h left to the cap; rule: $(python3 -c "print('the leg can still reach its end: no stop' if $need <= $left else 'the leg cannot reach its end before its cap: STOP')")"; } || echo "the numbers of the rule cannot be read"
  ls "$CD" | grep -E "^(resources_|TIME_CAP_|INTERRUPTED_|ALERT_)" | tr '\n' ' '; echo; tail -n 2 "$LANELOG" 2>/dev/null | cut -c1-200; exit 0
fi
mkdir -p "$RECDIR"
q=$(solver) && { why=$(chain $q) || alert "at the start of the watch: $why: nothing stopped, the watch does not run"; }
say "pause watch of $p leg $L started (process $$, one look every $POLL s, speed of the rule $SPEED units per hour)"
last=""
while :; do
  [ -f "$CD/started_at_$L" ] || fin "the leg was never started"
  for m in resources_$L.json TIME_CAP_$L INTERRUPTED_$L; do [ -f "$CD/$m" ] && fin "the leg has $m"; done
  q=$(solver) || fin "no solver process runs in w_$L (a machine restart or an end came first: the lane's own rule covers it)"
  if n=$(numbers); then
    read t left need <<< "$n"
    if python3 -c "import sys; sys.exit(0 if $need > $left else 1)"; then break; fi
    h=$(date '+%F %H'); [ "$h" != "$last" ] && { say "no stop: t $t, the leg needs $need h at the rule's speed, $left h left to the cap"; last=$h; }
  else
    h=$(date '+%F %H'); [ "$h" != "$last" ] && { say "the numbers of the rule cannot be read (solver log): no stop at this look"; last=$h; }
  fi
  sleep $POLL
done
say "STOP RULE MET: t $t, the leg needs $need h at the rule's speed, only $left h left to the cap"
# the process chain must be: lane -> timeout -> launcher -> solver
why=$(chain $q) || alert "$why: nothing stopped"
chain $q
cpu=$(awk '{print int(($14+$15)/100)}' /proc/$q/stat)
python3 - "$REC" <<EOF
import json, sys
json.dump(dict(what='deliberate stop of leg $L of $p under amendment 5 of the CYC24 pre-registration', decided_at='$(stamp)', t_now=$t, hours_needed_at_rule_speed=$need,
               hours_left_to_cap=$left, rule_speed_units_per_h=$SPEED, solver_pid=$q, solver_cpu_s=$cpu, launcher_pid=$rp, timeout_pid=$tp,
               lane_pid=${lp:-0}, lane_alive=bool('$lane_alive'), steps=[]), open(sys.argv[1], 'w'), indent=1)
EOF
step() { python3 - "$REC" "$1" <<'EOF'
import json, sys, time
d = json.load(open(sys.argv[1])); d['steps'].append(time.strftime('%F %T ') + sys.argv[2]); json.dump(d, open(sys.argv[1], 'w'), indent=1)
EOF
say "$1"; }
# 1. the ARVAR2 starter
if tmux has-session -t "=$ST" 2>/dev/null; then tmux kill-session -t "=$ST"; step "1. session $ST (ARVAR2 starter) ended; to be started again by hand after the lane"; else step "1. session $ST (ARVAR2 starter) was not there"; fi
# 2. the lane
if [ -n "$lane_alive" ]; then
  tmux kill-session -t "=$S" 2>/dev/null; gone $lp 20 || { kill $lp 2>/dev/null; gone $lp 10 || { kill -9 $lp 2>/dev/null; gone $lp 10; }; }
  alive $lp && alert "the lane (process $lp) could not be stopped: launcher and solver NOT touched"
  step "2. lane (process $lp, session $S) ended"
else
  step "2. the lane was not alive (no process, no session $S)"
fi
echo "$(date '+%m-%d %H:%M') CYC24 LANE STOPPED $p: leg $L stopped by the operator under amendment 5 of the pre-registration (GPU driver of the machine faulty, the leg could not reach its end before its cap); start the lane again with ops/cyc24_start.sh only after the cards answer again" >> "$LANELOG"
# 3. the launcher, then its timeout: no end record may be written
kill -9 $rp 2>/dev/null; gone $rp 20 || alert "the launcher (process $rp) could not be stopped: solver NOT touched"
kill -9 $tp 2>/dev/null; gone $tp 20 || alert "timeout (process $tp) could not be stopped: solver NOT touched"
[ -f "$CD/resources_$L.json" ] && alert "an end record of leg $L appeared: solver NOT touched"
step "3. launcher (process $rp) and timeout (process $tp) ended with signal 9; no end record"
# 4. the solver
kill $q 2>/dev/null
if gone $q $GRACE; then step "4. solver (process $q) ended after signal 15"
else
  kill -9 $q 2>/dev/null
  if gone $q $GRACE; then step "4. solver (process $q) ended after signal 9 (signal 15 had no effect within $GRACE s)"
  else step "4. solver (process $q) still in the process table after signals 15 and 9 (state $(awk '{print $3}' /proc/$q/stat 2>/dev/null)); the lane will answer ORPHAN_$L until it is gone"; fi
fi
[ -f "$CD/resources_$L.json" ] && alert "an end record of leg $L exists after the stop"
say "CYC24 PAUSE DONE $p $L: record $REC ; nothing was started; next: a person starts the lane with ops/cyc24_start.sh after the cards answer again"
