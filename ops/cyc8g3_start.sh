#!/bin/bash
# CYC8G3 (pre-registration results/method/e10/CYC8G3_PREREGISTRATION.md): start run A and run B of p131 with ops/cyc8g_lane.sh (one start per run).
# Run B (4 threads) was started first (see the correction below); run A (6 threads) starts on the card of the first F13FRIC lane that ends. GPU choice: a card with no compute process first (order 3 5 4 1 6), otherwise utilisation <= 25 % and < 20 GB in use;
# never GPU 0 or GPU 2. The chosen card is kept in <platform>/human_study/al_v2/gap_1208/cyc8g3_gpu_<A|B> so that a restart uses the same one.
# Each lane gets a placeholder in the shared scheduler (scripts/5_compute/gpusched_hold.sh). Safe to run again.
# usage: bash ops/cyc8g3_start.sh
cd "$(dirname "$(readlink -f "$0")")/.." || exit 1
EVO=$PWD; PLAT=/raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026; G=$PLAT/human_study/al_v2/gap_1208; p=p131
pick() {
  local c u m
  for c in 3 5 4 1 6; do [ -z "$(nvidia-smi -i $c --query-compute-apps=pid --format=csv,noheader 2>/dev/null)" ] && { echo $c; return; }; done
  for c in 3 5 4 1 6; do
    read u m <<< "$(nvidia-smi -i $c --query-gpu=utilization.gpu,memory.used --format=csv,noheader,nounits | tr -d ',')"
    [ "${u:-100}" -le 25 ] && [ "${m:-99999}" -lt 20000 ] && { echo $c; return; }
  done
}
start() {   # start <A|B> <threads>
  local R=$1 C=$2 s=biocage_cyc8g_${p}_$1 g
  grep -q "CYC8G LANE DONE" $G/lane_cyc8g_${p}_$R.log 2>/dev/null && return 0
  tmux has-session -t "=$s" 2>/dev/null && return 0
  g=$(cat $G/cyc8g3_gpu_$R 2>/dev/null)
  while [ -z "$g" ]; do g=$(pick); [ -n "$g" ] || sleep 600; done
  echo $g > $G/cyc8g3_gpu_$R
  tmux new-session -d -s $s "cd '$EVO' && bash ops/cyc8g_lane.sh $p $R $g $C"
  ( cd $PLAT && gpusched add --res cpu --threads $C --ram 64 --project biocage --name hold_$s --cmd "bash scripts/5_compute/gpusched_hold.sh $s" ) > /dev/null 2>&1
  echo "$(date '+%m-%d %H:%M') CYC8G3 run $R lane started on GPU $g" >> $G/cyc8g3_start.log
}
# 2026-12-23 03:05 correction. The first version started lane A at once and lane B when "count + 4 <= 32": lane A was still inside its quota check,
# so run B was admitted first (03:03, GPU 6) and lane A, bound to the same card, was left waiting; lane A was stopped before any FEBio start.
# Two 8-cycle runs on one card risk the 72-hour cap. Now: run B first if not started; run A starts when an F13FRIC lane has ENDED (its done file
# exists) and that lane's card has no compute process: the card and 6 threads are then free for the whole run.
start B 4
if [ ! -f $G/cyc8g3_gpu_A ] && ! grep -q "CYC8G LANE DONE" $G/lane_cyc8g_${p}_A.log 2>/dev/null; then
  while true; do
    g=""
    for f in $PLAT/human_study/al_v2/pilot_f13fric_lane_gpu*_p???.done; do
      [ -f "$f" ] || continue
      c=$(basename $f | sed 's/^pilot_f13fric_lane_gpu\([0-9]\)_.*/\1/')
      [ -z "$(nvidia-smi -i $c --query-compute-apps=pid --format=csv,noheader 2>/dev/null)" ] && { g=$c; break; }
    done
    [ -n "$g" ] && break
    sleep 60
  done
  echo $g > $G/cyc8g3_gpu_A
fi
start A 6
echo "$(date '+%m-%d %H:%M') CYC8G3 START DONE" >> $G/cyc8g3_start.log
