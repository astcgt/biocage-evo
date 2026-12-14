#!/bin/bash
# Starts the four CYC8DT lanes (one tmux window each in session biocage_cyc8dt). Safe to run again: a lane skips an ended or interrupted design.
cd "$(dirname "$0")/.." || exit 1
tmux has-session -t =biocage_cyc8dt 2>/dev/null || tmux new-session -d -s biocage_cyc8dt -n info "echo CYC8DT lanes; sleep infinity"
for x in 3:pilot_cyc8m03rNdt:p065 5:pilot_cyc8m03rNdt:p094 6:pilot_cyc8m03GNdt:p064 0:pilot_cyc8m03GNdt:p082; do
  IFS=: read g s p <<< "$x"
  pgrep -u "$USER" -f "cyc8dt_lane.sh $g $s $p" > /dev/null && continue
  tmux new-window -d -t biocage_cyc8dt -n $p "bash $PWD/ops/cyc8dt_lane.sh $g $s $p"
done
