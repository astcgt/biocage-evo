#!/bin/bash
# Time limit for one solver start of a round-2 lane (PI 2026-12-23, pending item 85 (f): an insertion that does not end is stopped and counted "not computable").
#   r2_cap_run.sh <limit in seconds> '<run folder glob>' <marker file name> -- <command ...>
# Runs the command. At the limit: TERM to the command; then every febio4 process of this user whose working folder is one of the run folders
# is stopped (TERM, after 20 s KILL), and the marker file is written into each run folder (and beside the glob when no run folder exists).
# A process in any other folder is never touched. Exit code: the command's own, or 124 at the limit.
CAP=$1; GLOB=$2; MARK=$3; [ "$4" = -- ] || { echo "usage: r2_cap_run.sh <seconds> '<run folder glob>' <marker> -- <command ...>"; exit 2; }; shift 4
timeout -s TERM "$CAP" "$@"; rc=$?
[ $rc -eq 124 ] || exit $rc
mine() { for q in $(pgrep -u "$(id -u)" -x febio4); do c=$(readlink /proc/$q/cwd 2>/dev/null); for d in $GLOB; do [ -d "$d" ] && [ "$c" = "$(readlink -f "$d")" ] && echo $q; done; done; }
for q in $(mine); do kill -TERM $q 2>/dev/null; done
for i in $(seq 20); do [ -z "$(mine)" ] && break; sleep 1; done
for q in $(mine); do kill -KILL $q 2>/dev/null; done
n=0; for d in $GLOB; do [ -d "$d" ] && { date '+%Y-%m-%d %H:%M:%S' > "$d/$MARK"; echo "limit ${CAP} s" >> "$d/$MARK"; n=$((n+1)); }; done
[ $n -eq 0 ] && { date '+%Y-%m-%d %H:%M:%S' > "$(dirname "$GLOB")/${MARK}_$(basename "$GLOB" | tr -d '*')"; }
exit 124
