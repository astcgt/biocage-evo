#!/bin/bash
# ARVAR2 stop (pre-registration results/method/fric/ARVAR2_PREREGISTRATION.md, amendment 2 point (1), amendment 3, amendment 4): the ONE way to stop
# the study from outside, in every phase (the starter waits; the lane session waits for its placeholder; a window runs; the read runs).
# Why a program: the stop rule was text, and four readings of that text found four gaps (layer-B audit 2026-12-30a, item D-20261230-21).
# What it does, in this order:
#   (1) writes the alert file gap_1208/arvar2/alert (first line = the reason). The starter and the foreman's restart block refuse while it is there.
#       An alert that is there already is NOT overwritten (its first line is kept; the stop is written to stop.log).
#   (2) ONE loop, one look every LOOK s, until this holds on TWO looks in a row:
#         no session of the three (biocage_arvar2_start, biocage_arvar2, biocage_arvar2_read),
#         no process of the three programs (starter, lane with its card-lock watcher, read, the waiting launcher shell of run_after_hold.sh),
#         no launcher (scripts/5_compute/h47_restart_pilot.py run, with its timeout parent) for the two case folders pilot_arvarr/p110, pilot_arvarr/p036,
#         no solver whose folder is one of the two window folders (pilot_arvarr/p110/w_flexion, pilot_arvarr/p036/w_LB_left).
#       In every look: a session that is there is stopped (exact name); a solver that is there is ended with scripts/5_compute/kill_febio.sh
#       (SIGTERM). A solver that is still there KILL_AFTER s (600) after its first SIGTERM gets SIGKILL: the project watchdog writes an error line
#       into the log of a solver without progress for 45 minutes, and the unchanged read would take that line, before the hold, for "the variant
#       cannot compute this motion" (not_computable, study verdict 不通過). A stop from outside must not become that.
#       The launcher is NOT ended: when it is there without a solver (it waits for the launch lock, which has no time limit), the loop waits for the
#       solver and ends that; the launcher then writes its end record and ends by itself. The lane's card-lock watcher is NOT ended (at most 180 s).
#       The loop has no time limit; every change of what it waits for is printed, and one line every 60 s.
#   (3) looks at the two placeholders in the shared scheduler (hold_biocage_arvar2, hold_biocage_arvar2_read): a running one ends by itself within
#       60 s after its session is gone (waited for, at most PH_WAIT s); a QUEUED one ends by itself when it is admitted and costs nothing until then:
#       it is reported as its own outcome and NOT waited for. This program never calls the scheduler but `gpusched status`.
#   (4) writes what the stop left: per window (not started / started with an end record / started without one) and for the read (not used / used).
# What a stop costs (deliberate, amendment 4 with its corrections): a window whose launcher was alive at the stop has used its ONE start as soon as
# the launcher has written the start mark (just before the solver call); the lane never runs it again. A launcher that refuses before the mark (no
# valid preflight, too few idle cores) leaves the start unused. After a stop the alert STAYS. Stopped before the read phase: removing the alert
# lets the starter (or the foreman's restart block) go on: a stopped window is not run again, the steps that are left run, then the ONE read.
# Stopped in the read phase: removing the alert does not bring the read back; the starter writes a new alert and a person decides.
# Only programs started in the three sessions are stopped; a starter, lane or read that runs outside tmux is seen and waited for, not ended.
# It never removes a file, never writes a done-marker, never touches gap_1208/arvar2/release_item101, the ledger, a start mark or an end record.
# usage (computes nothing; plain tmux because the loop may take minutes):
#   tmux new-session -d -s biocage_arvar2_stop "bash <evo>/ops/arvar2_stop.sh stop '<reason, at least 10 characters>'"
#   bash ops/arvar2_stop.sh list          prints what it sees (sessions, processes, placeholders, markers) and writes NOTHING
# log: gap_1208/arvar2/stop.log     last line: ARVAR2 STOP DONE <outcome of the placeholders>
# exit: 0 stopped (placeholders gone or queued); 2 usage; 3 refused (the study has ended; another stop is running); 4 a placeholder still runs, or
#       the scheduler could not be read (the sessions, processes and solvers are stopped in both cases).
# ARVAR_PLATFORM (a folder that holds the file THIS_IS_A_STAND_IN) is for the walk on stand-ins only: session names end in _standin, the solver's
# process name is ARVAR_STANDIN_SOLVER, times are short (ARVAR_STANDIN_SFX, which must begin with _standin, gives a test its own session names). A walk never sees the real study: every process is matched by its folder under the root.
E=$(dirname "$(readlink -f "$0")"); SFX=""; SOLVER=febio4; LOOK=5; PH_WAIT=150; TELL=60; KILL_AFTER=600
if [ -n "$ARVAR_PLATFORM" ]; then [ -f "$ARVAR_PLATFORM/THIS_IS_A_STAND_IN" ] || { echo "ARVAR_PLATFORM is set and is not a stand-in folder: refused"; exit 2; }; SFX=${ARVAR_STANDIN_SFX:-_standin}; SOLVER=${ARVAR_STANDIN_SOLVER:-febio4}; LOOK=1; PH_WAIT=12; TELL=5; KILL_AFTER=6
  case "$SFX" in _standin|_standin_[a-z0-9]*) ;; *) echo "ARVAR_STANDIN_SFX must begin with _standin: refused"; exit 2;; esac; fi     # tmux names are machine-wide: a test takes its own ending
cd "${ARVAR_PLATFORM:-$E/../../biocage_simulation_test_oct2026}" || exit 1
ROOT=$(pwd -P); A=human_study/al_v2; M=$A/gap_1208/arvar2; LOG=$M/stop.log; WS=$A/pilot_arvarr
SESS="biocage_arvar2_start$SFX biocage_arvar2$SFX biocage_arvar2_read$SFX"
WINS="p110:flexion p036:LB_left"
OUT=$E/../results/method/fric/arvar2.json; READP=$E/arvar2_read.py
[ -n "$SFX" ] && { OUT=$ARVAR_PLATFORM/arvar2.json; READP=$ARVAR_PLATFORM/standin_read.py; }
stamp() { date '+%F %T'; }

scan() {   # one line per process that belongs to the study under THIS root: <kind> <pid> <what>. Kinds: starter lane read inner launcher solver
  python3 - "$ROOT" "$SOLVER" "$E" "$READP" "$WS" "$WINS" "$SESS" <<'PY'
import os, sys
root, solver, E, readp, ws, wins, sess = sys.argv[1:8]
rp = os.path.realpath; me = os.getuid(); mine = {os.getpid(), os.getppid()}
cases = {rp(os.path.join(root, ws, x.split(':')[0])): x.split(':')[0] for x in wins.split()}
wdirs = {rp(os.path.join(root, ws, x.split(':')[0], 'w_' + x.split(':')[1])): x.replace(':', '/w_') for x in wins.split()}
prog = {rp(os.path.join(E, 'arvar2_start.sh')): 'starter', rp(os.path.join(E, 'arvar2_lane.sh')): 'lane', rp(readp): 'read'}
names = set(sess.split()); base = {os.path.basename(k): v for k, v in prog.items()}
for q in sorted(int(x) for x in os.listdir('/proc') if x.isdigit()):
    if q in mine: continue
    try:
        if os.stat('/proc/%d' % q).st_uid != me: continue
        cwd = os.readlink('/proc/%d/cwd' % q); argv = open('/proc/%d/cmdline' % q, 'rb').read().decode('utf-8', 'replace').split('\0')[:-1]
        comm = open('/proc/%d/comm' % q).read().strip()
    except OSError: continue
    if comm == solver and cwd in wdirs: print('solver', q, wdirs[cwd]); continue
    ip = os.path.basename(argv[0]); first = next((x for x in argv[1:] if not x.startswith('-')), None)
    script = first if (ip in ('bash', 'sh', 'dash') or ip.startswith('python')) else None
    kind = None                                                # a launcher is tied to the root by its case folder, the read by its own path;
    for i, a in enumerate(argv):                               # starter, lane and the waiting launcher shell must have the platform root as their folder
        if a.endswith('h47_restart_pilot.py') and argv[i + 1:i + 2] == ['run'] and len(argv) > i + 2 and rp(os.path.join(cwd, argv[i + 2])) in cases:
            kind = ('launcher', cases[rp(os.path.join(cwd, argv[i + 2]))] + (' (timeout parent)' if os.path.basename(argv[0]) == 'timeout' else '')); break
        if a.endswith('run_after_hold.sh') and argv[i + 1:i + 2] == ['--inner'] and len(argv) > i + 2 and argv[i + 2] in names:
            if cwd == root: kind = ('inner', argv[i + 2])
            break
        if i > 0 and os.path.basename(a) in base and script == a:    # the program's file as the script of a shell or of python, not as the argument of a viewer
            k = prog.get(rp(a)) if a.startswith('/') else base[os.path.basename(a)]      # a relative path is taken by its name
            if k == 'read' and (rp(a) == rp(readp) or cwd == root): kind = ('read', '')
            elif k in ('starter', 'lane') and cwd == root: kind = (k, '')
            if kind: break
    if kind: print(kind[0], q, kind[1])
PY
}
sessions() { local s; for s in $SESS; do tmux has-session -t "=$s" 2>/dev/null && echo "$s"; done; }
holds() {   # <name> <queued|running> for the two placeholders, from the two sections of `gpusched status` (the list of ended jobs is not read)
  gpusched status 2>/dev/null | awk -v a="hold_biocage_arvar2$SFX" -v b="hold_biocage_arvar2_read$SFX" '
    /^=== / { sec = ($0 ~ /^=== 佇列/) ? "queued" : (($0 ~ /^=== 執行中/) ? "running" : "") ; if (sec == "running") seen = 1; next }
    sec != "" && ($2 == a || $2 == b) { print $2, sec }
    END { if (!seen) print "UNREADABLE" }'          # no section of running jobs in the output: the scheduler was not read; never taken as "none"
}
marks() {
  local pw p w W
  for pw in $WINS; do p=${pw%%:*}; w=${pw##*:}; W=$WS/$p
    if [ ! -e $W/started_at_$w ]; then echo "window $p $w: not started"
    elif [ -f $W/resources_$w.json ]; then echo "window $p $w: started, end record there ($(tr -d '\n ' < $W/resources_$w.json | cut -c1-90)); the lane will NOT run it again"
    else echo "window $p $w: started, NO end record; the lane will mark it interrupted and NOT run it again"; fi
  done
  if [ -f "$OUT" ]; then echo "read: the study file is there (the read ended)"
  elif [ -f "$OUT.read_started" ]; then echo "read: THE ONE READ IS USED (read marker there, no study file): a person decides"
  elif [ -f $M/read_run.log ]; then echo "read: not used (no read marker, no study file); its launcher log is there without a done-marker, so the starter will NOT start the read by itself: a person decides"
  else echo "read: not used (no read marker, no study file)"; fi
  [ -f $A/pilot_arvar2_lane.log ] && echo "lane log: there ($(grep -c . $A/pilot_arvar2_lane.log) lines; last: $(tail -1 $A/pilot_arvar2_lane.log | cut -c1-110))" || echo "lane log: absent (the lane never began)"
  [ -f $M/gpu_seconds.tsv ] && echo "ledger: $(grep -c '^START' $M/gpu_seconds.tsv) START, $(grep -c '^END' $M/gpu_seconds.tsv) END" || echo "ledger: absent"
  [ -s $M/release_item101 ] && echo "release file: there" || echo "release file: absent or empty"
  for f in lane.done read.done all.done alert; do [ -f $M/$f ] && echo "$f: $(head -1 $M/$f | cut -c1-150)"; done
}

case "${1:-}" in
  list)
    [ $# -eq 1 ] || { echo "usage: arvar2_stop.sh list"; exit 2; }
    echo "root $ROOT"; s=$(sessions); echo "sessions: ${s:-none}" | tr '\n' ' '; echo
    p=$(scan); [ -n "$p" ] && echo "$p" | sed 's/^/process: /' || echo "processes: none"
    h=$(holds); [ -n "$h" ] && echo "$h" | sed 's/^/placeholder: /' || echo "placeholders: none"
    marks; exit 0 ;;
  stop) ;;
  *) echo "usage: arvar2_stop.sh stop '<reason, at least 10 characters>'   |   arvar2_stop.sh list"; exit 2 ;;
esac
[ $# -eq 2 ] && [ ${#2} -ge 10 ] || { echo "usage: arvar2_stop.sh stop '<reason, at least 10 characters>'   (the reason is the first line of the alert file)"; exit 2; }
REASON=$(printf '%s' "$2" | tr '\n' ' ')
[ -d $A/gap_1208 ] || { echo "no folder $A/gap_1208 under $ROOT: refused"; exit 2; }
[ -f $M/all.done ] && { echo "ARVAR2 has ended ($M/all.done): nothing to stop, refused"; exit 3; }
mkdir -p $M
exec 7> $M/stop.lock; flock -n 7 || { echo "another ARVAR2 stop is running: refused"; exit 3; }
say() { echo "$(stamp) $*" | tee -a $LOG; }
say "ARVAR2 stop (pid $$): $REASON"
marks | sed 's/^/   before: /' | tee -a $LOG
if [ -s $M/alert ]; then say "an alert is there already and is kept as it is: $(head -1 $M/alert | cut -c1-150)"
else echo "$(stamp) stopped from outside by ops/arvar2_stop.sh: $REASON" > $M/alert; say "alert file written"; fi

clean=0; last=""; t_tell=0; declare -A t_term
while :; do
  for s in $(sessions); do tmux kill-session -t "=$s" 2>/dev/null && say "session $s stopped"; done
  [ -s $M/alert ] || { echo "$(stamp) stopped from outside by ops/arvar2_stop.sh: $REASON" > $M/alert; say "the alert file was gone: written again"; }
  P=$(scan); S=$(sessions)
  for pw in $WINS; do
    wf=${pw%%:*}/w_${pw##*:}
    echo "$P" | grep -q "^solver [0-9]* $wf\$" || continue
    [ -n "${t_term[$wf]:-}" ] || t_term[$wf]=$(date +%s)
    if [ $(( $(date +%s) - ${t_term[$wf]} )) -lt $KILL_AFTER ]; then bash scripts/5_compute/kill_febio.sh $WS/$wf 2>&1 | sed "s/^/$(stamp)    kill_febio.sh: /" | tee -a $LOG
    else for q in $(echo "$P" | awk -v w="$wf" '$1 == "solver" && $3 == w { print $2 }'); do
           kill -9 $q 2>/dev/null && say "solver $q of $wf was still there $KILL_AFTER s after its first SIGTERM: SIGKILL (before the watchdog's 45-minute stall rule can write an error line into its log)"; done; fi
  done
  if [ -z "$P" ] && [ -z "$S" ]; then
    clean=$((clean + 1)); [ $clean -ge 2 ] && break
  else
    clean=0; now=$(echo "$P" | awk '{ print $1 }' | sort | uniq -c | tr -s ' \n' ' '); [ -n "$S" ] && now="$now sessions: $(echo $S)"
    if echo "$P" | grep -q "^launcher " && ! echo "$P" | grep -q "^solver "; then now="$now (a launcher without a solver: waiting for the solver; the launcher is not ended)"; fi
    if [ "$now" != "$last" ] || [ $(( $(date +%s) - t_tell )) -ge $TELL ]; then say "waiting for the end of: $now"; last=$now; t_tell=$(date +%s); fi
  fi
  sleep $LOOK
done
say "no session, no process of the three programs, no launcher and no solver of the two windows, on two looks in a row"

t0=$(date +%s); ph=none; rc=0
while :; do
  H=$(holds)
  if [ "$H" = UNREADABLE ]; then if [ $(( $(date +%s) - t0 )) -ge $PH_WAIT ]; then ph=unreadable; rc=4; break; fi; sleep $LOOK; continue; fi
  if [ -z "$H" ]; then break; fi
  if ! echo "$H" | grep -q " running\$"; then ph=queued; break; fi
  if [ $(( $(date +%s) - t0 )) -ge $PH_WAIT ]; then ph=running; rc=4; break; fi
  sleep $LOOK
done
case $ph in
  none)    say "placeholders: none in the queue and none running" ;;
  queued)  say "placeholders: QUEUED: $(echo $H). It ends by itself when the scheduler admits it (its session is gone) and holds no thread until then; not waited for. Before the study is started again, see that it is gone (gpusched status)" ;;
  unreadable) say "placeholders: the scheduler could NOT BE READ for $PH_WAIT s (gpusched status gave no list of running jobs): not known. A person looks" ;;
  running) say "placeholders: STILL RUNNING after $PH_WAIT s: $(echo $H). A person looks (gpusched status)" ;;
esac
marks | sed 's/^/   after: /' | tee -a $LOG
if [ -f $M/read_run.log ] && [ ! -f "$OUT" ]; then say "the alert stays. The study was stopped in its read phase: removing the alert does NOT bring the read back; the starter writes a new alert (the read's launcher log has no done-marker) and a person decides"
else say "the alert stays. Removing it lets the starter or the foreman's restart block go on: a stopped window is not run again, the steps that are left run, then the ONE read. Keep the alert to keep the study stopped"; fi
say "ARVAR2 STOP DONE placeholders $ph"
exit $rc
