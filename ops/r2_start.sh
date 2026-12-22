#!/bin/bash
# Start one round-2 lane in tmux and register its placeholder in the shared account scheduler (account rule of 2026-12-23: a BIOCAGE lane
# runs outside gpusched, so it holds its declared threads there while its tmux session lives).
#   r2_start.sh <tmux session> <threads> <kind: febio | gpufe> <lane command ...>
# febio: placeholder name hold_<session> (the platform's wait_quota.sh counts the FEBio processes of the lane itself, not the placeholder).
# gpufe: placeholder name gpufe_<session>: the gpufe process is NOT a FEBio process, so wait_quota.sh cannot see it; a gpusched job whose name
#        does not start with hold_ IS counted by wait_quota.sh, which makes the 2 gpufe threads visible to the FEBio lanes.
# Refuses a session name that exists. Prints what it did. Check `gpusched status` before the first lane of a batch (other projects' jobs).
PLAT="$(cd "$(dirname "$(readlink -f "$0")")/../../biocage_simulation_test_oct2026" && pwd)"
s=$1; n=$2; kind=$3; shift 3
[ -n "$s" ] && [ -n "$n" ] && [ $# -ge 1 ] || { echo "usage: r2_start.sh <tmux session> <threads> <febio|gpufe> <lane command ...>"; exit 2; }
case "$kind" in febio) name=hold_$s ;; gpufe) name=gpufe_$s ;; *) echo "kind must be febio or gpufe"; exit 2 ;; esac
tmux has-session -t "=$s" 2>/dev/null && { echo "REFUSED: tmux session $s exists"; exit 3; }
pre=""; while IFS='=' read -r k v; do pre+="$k=$(printf %q "$v") "; done < <(env | grep '^R2_')     # R2_* settings of the caller (windows, caps) reach the lane: tmux does not pass the caller's environment
tmux new-session -d -s "$s" "${pre}$*" || { echo "tmux start failed"; exit 1; }
( cd "$PLAT" && gpusched add --res cpu --threads "$n" --ram 64 --project biocage --name "$name" --cmd "bash scripts/5_compute/gpusched_hold.sh $s" ) 2>&1 | tail -n 2
echo "started tmux session $s ($n threads, placeholder $name): $*"
