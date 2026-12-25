#!/bin/bash
# Second screen check, the whole chain without a session (results/gpufe_verify/v2/GPUFE_SCREEN2_PREREGISTRATION.md):
#   1. the stand-in on two tuning designs (p038 and p139, names dev_scr2s_*, markers in logs/screen2_standin_s/): both
#      lanes at once, and the first flexion runs on a small-step deck. Its numbers are no result and no gate.
#   2. the registered check on the test designs (fit_screen2_autopilot.sh), started only when the stand-in ended with a
#      verdict line and all four of its windows have an answer (their STATES are read, not their values).
# When the stand-in does not get there, nothing of the registered check is started and no test name is used.
# usage: bash fit_screen2_chain.sh        (in tmux; it can be started again at any time)
set -u
HERE=$(cd "$(dirname "$0")" && pwd); SS=$HERE/../../results/gpufe_verify/v2/logs/screen2_standin_s; PY=/opt/tljh/user/bin/python3
export STANDIN_ONLY=p038,p139 STANDIN_TAG=s
mkdir -p "$SS"; cd "$HERE" || exit 2
note() { echo "$(date '+%F %T') chain: $*" >> "$SS/chain.log"; }
if [ ! -e "$SS/read.done" ]; then
  bash fit_screen2_autopilot.sh standin; rc=$?
  [ $rc -eq 0 ] && [ -e "$SS/read.done" ] || { note "the stand-in did not end (exit $rc): the registered check is NOT started"; exit 9; }
fi
n=$($PY fit_screen2_read.py states all "$SS" prefix=dev_scr2s_ group=tuning only=$STANDIN_ONLY | grep -cE '^lane [ab] [^ ]+ answer \|')
[ "$n" = 4 ] || { note "stand-in windows with an answer: $n of 4: the registered check is NOT started (see $SS/states_a.txt, states_b.txt)"; exit 9; }
note "the stand-in ended with a verdict line and 4 of 4 windows answered: the registered check starts"
unset STANDIN_ONLY STANDIN_TAG
exec bash fit_screen2_autopilot.sh
