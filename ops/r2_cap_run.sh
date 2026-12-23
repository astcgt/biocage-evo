#!/bin/bash
# Time limit for one solver step of a round-2 lane (PI 2026-12-23, pending item 85 (f): an insertion that does not end is stopped and counted "not computable").
#   r2_cap_run.sh <limit in seconds> '<run folder glob>' <marker> [phase <log name> <marker 2>] -- <command ...>
# Runs the command in its own session. Before the limit: nothing is done, the exit code is the command's own.
# At the limit: TERM to every process of that session (the command and everything it started; after 20 s KILL), and to every febio4 process of this user
# whose working folder is a run folder or a folder below it (w_<window>). A process of another session in any other folder is never touched.
# Which marker is written into each run folder (and beside the glob when no run folder exists) is decided AFTER the stop:
#   without "phase": <marker>, exit 124.
#   with "phase":    the step has a first phase that writes <run folder>/<log name> (round 2: the insertion; the windows that the same step runs afterwards
#                    inside the run folder write their own logs in w_<window>). No normal end in that log -> the first phase did not end inside the limit:
#                    <marker>, exit 124. Normal end in that log -> the first phase ended inside the limit and the stop met only what came after it:
#                    <marker 2>, exit 122. So the limit times the first phase only (round-2 amendment 2026-12-23b).
CAP=$1; GLOB=$2; MARK=$3; shift 3; PLOG=; MARK2=
if [ "$1" = phase ]; then PLOG=$2; MARK2=$3; shift 3; fi
[ "$1" = -- ] && [ -n "$MARK" ] && [ $# -ge 2 ] || { echo "usage: r2_cap_run.sh <seconds> '<run folder glob>' <marker> [phase <log name> <marker 2>] -- <command ...>"; exit 2; }; shift
FLAG=$(mktemp -u)
setsid "$@" & pid=$!                                      # a background child of a script is no group leader, so setsid runs the command itself: session id = $pid
trap 'kill -TERM -- -$pid 2>/dev/null' TERM INT HUP       # a stop of this wrapper stops the step too
( sleep "$CAP" & s=$!; trap 'kill $s 2>/dev/null; exit 0' TERM; wait $s; : > "$FLAG"; kill -TERM -- -$pid 2>/dev/null ) & timer=$!
wait $pid; rc=$?
kill $timer 2>/dev/null; wait $timer 2>/dev/null
[ -f "$FLAG" ] || exit $rc                                # ended before the limit
rm -f "$FLAG"
mine() { for q in $(pgrep -u "$(id -u)" -x febio4); do c=$(readlink /proc/$q/cwd 2>/dev/null); for d in $GLOB; do [ -d "$d" ] || continue; r=$(readlink -f "$d"); case "$c" in "$r"|"$r"/*) echo $q;; esac; done; done; }
left() { pgrep -s $pid; mine; }
for q in $(mine); do kill -TERM $q 2>/dev/null; done
for i in $(seq 20); do [ -z "$(left)" ] && break; sleep 1; done
kill -KILL -- -$pid 2>/dev/null; for q in $(mine); do kill -KILL $q 2>/dev/null; done
for i in 1 2 3 4 5; do [ -z "$(left)" ] && break; sleep 1; done
[ -z "$(left)" ] || echo "r2_cap_run.sh: processes still alive after KILL: $(left | tr '\n' ' ')"
M=$MARK; out=124
if [ -n "$PLOG" ]; then for d in $GLOB; do [ -f "$d/$PLOG" ] && tail -c 4000 "$d/$PLOG" | grep -q 'N O R M A L   T E R M I N A T I O N' && { M=$MARK2; out=122; }; done; fi
n=0; for d in $GLOB; do [ -d "$d" ] && { date '+%Y-%m-%d %H:%M:%S' > "$d/$M"; echo "limit ${CAP} s" >> "$d/$M"; n=$((n+1)); }; done
[ $n -eq 0 ] && { date '+%Y-%m-%d %H:%M:%S' > "$(dirname "$GLOB")/${M}_$(basename "$GLOB" | tr -d '*')"; }
exit $out
