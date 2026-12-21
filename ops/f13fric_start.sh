#!/bin/bash
# F13FRIC (pre-registration results/method/fric/F13FRIC_PREREGISTRATION.md): start the two lanes once the three CYC8G run B lanes no longer run
# (their logs say "CYC8G LANE DONE", or their tmux sessions are gone). Those runs have a 72-hour one-start cap and must not lose cores to a new lane.
# Then: refresh an outdated launch preflight of the four decks (a gate file may have changed since the build; a refused start would be read as
# "no checkpoint"), pick two GPUs of 3 / 5 / 6 with utilisation <= 25 % and less than 20 GB in use, start the lanes in tmux. Safe to run again:
# a lane with its done file or a live session is not started again, and ops/f13fric_lane.sh never reruns a started step.
# usage: bash ops/f13fric_start.sh      log: platform human_study/al_v2/pilot_f13fric_lanes.log
cd "$(dirname "$(readlink -f "$0")")/.." || exit 1
EVO=$PWD; PLAT=/raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026; A=$PLAT/human_study/al_v2; G=$A/gap_1208; LOG=$A/pilot_f13fric_lanes.log
stamp() { date '+%m-%d %H:%M'; }
LANE_A="p003 p048"; LANE_B="p027 p115"
done_file() { echo "$A/pilot_f13fric_lane_gpu"*"_$(echo "$*" | tr ' :' '_-').done"; }
while true; do
  busy=0
  for p in p094 p110 p036; do
    grep -q "CYC8G LANE DONE" $G/lane_cyc8g_${p}_B.log 2>/dev/null && continue
    tmux has-session -t =biocage_cyc8g_${p}_B 2>/dev/null && busy=1
  done
  [ $busy -eq 0 ] && break
  sleep 300
done
cd $PLAT || exit 1
for p in $LANE_A $LANE_B; do
  ls -d $A/pilot_mu03G/${p}_gpu* > /dev/null 2>&1 && continue
  python3 -c "import sys; sys.path.insert(0, 'scripts/5_compute'); import h24_preflight as h; d = 'human_study/al_v2/pilot_mu03G/$p'; print('$p preflight valid' if h.valid(d) else '$p preflight refreshed: %s' % h.check(d)['ok'])" >> $LOG 2>&1
done
for L in A B; do
  [ $L = A ] && items=$LANE_A || items=$LANE_B
  ls $(done_file $items) > /dev/null 2>&1 && { echo "$(stamp) lane $L already done" >> $LOG; continue; }
  tmux has-session -t =biocage_f13fric_$L 2>/dev/null && { echo "$(stamp) lane $L session is alive" >> $LOG; continue; }
  while true; do
    g=""
    for c in 3 5 6; do
      tmux list-sessions -F '#{session_name}' 2>/dev/null | grep -q "^biocage_f13fric_.*_gpu$c\$" && continue          # taken by the other lane
      read u m <<< "$(nvidia-smi -i $c --query-gpu=utilization.gpu,memory.used --format=csv,noheader,nounits | tr -d ',')"
      [ "${u:-100}" -le 25 ] && [ "${m:-99999}" -lt 20000 ] && { g=$c; break; }
    done
    [ -n "$g" ] && break
    echo "$(stamp) lane $L: no free GPU of 3 / 5 / 6, retry in 10 min" >> $LOG; sleep 600
  done
  echo "$(stamp) lane $L start on GPU $g: $items" >> $LOG
  tmux new-session -d -s biocage_f13fric_$L "cd '$EVO' && bash ops/f13fric_lane.sh $g $items"
  tmux new-session -d -s biocage_f13fric_${L}_gpu$g "while tmux has-session -t =biocage_f13fric_$L 2>/dev/null; do sleep 60; done"   # holds the GPU claim for the picker above
  sleep 90                                                                                                                  # let the first lane load its GPU before the second one picks
done
echo "$(stamp) F13FRIC START DONE" >> $LOG
