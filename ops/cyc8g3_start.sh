#!/bin/bash
# CYC8G3 (pre-registration results/method/e10/CYC8G3_PREREGISTRATION.md): start run A and run B of p131 with ops/cyc8g_lane.sh (one start per run).
# Run A (6 threads) starts at once. Run B (4 threads) starts when the quota count leaves room for it (the four F13FRIC lanes hold 24 threads), so that
# its GPU is picked at that moment. GPU choice: a card with no compute process first (order 3 5 4 1 6), otherwise utilisation <= 25 % and < 20 GB in use;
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
start A 6
if [ ! -f $G/cyc8g3_gpu_B ]; then
  until [ $(( $(bash $PLAT/scripts/5_compute/wait_quota.sh --count) + 4 )) -le 32 ]; do sleep 120; done
fi
start B 4
echo "$(date '+%m-%d %H:%M') CYC8G3 START DONE" >> $G/cyc8g3_start.log
