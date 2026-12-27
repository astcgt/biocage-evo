#!/bin/bash
# Idea chain of arm B for one configured batch of round 2, run without a session (start it in tmux).
# usage: bash ops/r2_idea_chain.sh <batch> [name of the lessons table to take]
#   1. takes the lessons table by hash, if a name is given and the batch has taken none (python ops/r2_learn.py take; BEFORE the first ideator)
#   2. runs the chain: a test batch through `python ops/r2_ideation.py all`, a real batch through `python ops/r2_round.py arm-b`
#      (naive, tag, cap, senior, mentor, tag of the specifications, compile, lot, audit lane, isolation, proposals, table per ideator kind)
#   3. counts what each step handed on (python ops/r2_learn.py yield)
# A step that finished is not run again: the take record and the files of every step are kept, and the ideation program goes on from them.
# Events: work/round2/<batch>/learn/chain_events.log. Stop between steps: touch work/round2/<batch>/learn/STOP_CHAIN.
# At most 3 role processes are alive (the ideation program holds that number). One chain per batch (lock file).
set -u
EVO="$(cd "$(dirname "$0")/.." && pwd)"; cd "$EVO" || exit 2
b="${1:?usage: bash ops/r2_idea_chain.sh <batch> [lessons table]}"; tab="${2:-}"
d="work/round2/$b"; L="$d/learn"; ev="$L/chain_events.log"
[ -f "$d/config.json" ] || { echo "batch $b is not configured: python ops/r2_round.py init $b --round N [--test]"; exit 2; }
mkdir -p "$L"
say() { echo "$(date '+%F %T') $*" | tee -a "$ev"; }
exec 9> "$L/chain.lock"; flock -n 9 || { echo "a chain of batch $b is running (lock $L/chain.lock)"; exit 2; }
stop() { [ -e "$L/STOP_CHAIN" ] && { say "STOP file found before $1: ended, nothing started"; exit 0; }; }
step() { # name, command...
  local n="$1"; shift; stop "$n"; say "START $n"
  if "$@" >> "$L/chain_$n.out" 2>&1; then say "DONE $n: $(tail -1 "$L/chain_$n.out" | cut -c1-300)"; else say "FAILED $n (exit $?): $(tail -2 "$L/chain_$n.out" | tr '\n' ' ' | cut -c1-400)"; exit 1; fi
}
test_batch=$(python3 -c "import json,sys; print(int(bool(json.load(open(sys.argv[1])).get('test'))))" "$d/config.json")
if [ -n "$tab" ] && [ ! -f "$L/lessons_taken.json" ]; then step take python ops/r2_learn.py take "$b" "$tab"; fi
if [ "$test_batch" = 1 ]; then step chain python ops/r2_ideation.py all "$b"; else step chain python ops/r2_round.py arm-b "$b"; fi
step yield python ops/r2_learn.py yield "$b"
say "END idea chain of batch $b"
