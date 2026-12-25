#!/bin/bash
# Picks a card for one gpufe run and prints its number; the run takes the lowest place among the account's work.
# A card is taken only when three samples 20 s apart all show a use of at most FIT_MAX_UTIL % (default 25) and at least
# FIT_MIN_FREE_MIB (default 16000) of free memory, and the shared scheduler (gpusched) has no GPU job waiting in its queue
# (a queue that cannot be read counts as waiting). Order of preference: FIT_CARDS (default "3 5 4 1 6 0 2").
# It waits up to FIT_WAIT_S seconds (default 604800). Exit 1: the wait ran out, or the file <lane folder>/YIELD exists.
# usage: CARD=$(bash fit_pick_card.sh <lane folder>) || ...
set -u
S=$1; MINFREE=${FIT_MIN_FREE_MIB:-16000}; MAXUTIL=${FIT_MAX_UTIL:-25}; CARDS=${FIT_CARDS:-3 5 4 1 6 0 2}
q() { nvidia-smi --query-gpu="$1" --format=csv,noheader,nounits -i "$2" 2>/dev/null | head -n 1 | tr -d ' '; }
queue_waits() {
  local t; t=$(timeout 60 gpusched status 2>/dev/null) || return 0
  echo "$t" | awk '/^=== 佇列/{f=1; next} /^=== /{f=0} f && $3=="gpu"{n++} END{exit !(n>0)}'
}
card_ok() {
  local c=$1 i u m
  for i in 1 2 3; do
    u=$(q utilization.gpu "$c"); m=$(q memory.free "$c")
    [ "${u:-100}" -le "$MAXUTIL" ] 2>/dev/null && [ "${m:-0}" -ge "$MINFREE" ] 2>/dev/null || return 1
    [ $i -lt 3 ] && sleep 20
  done; return 0
}
w=0
while :; do
  [ -e "$S/YIELD" ] && exit 1
  if ! queue_waits; then for c in $CARDS; do card_ok "$c" && { echo "$c"; exit 0; }; done; fi
  w=$((w + 180)); [ $w -ge "${FIT_WAIT_S:-604800}" ] && exit 1; sleep 120
done
