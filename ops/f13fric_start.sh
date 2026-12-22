#!/bin/bash
# F13FRIC (pre-registration results/method/fric/F13FRIC_PREREGISTRATION.md, amendment of 2026-12-23): start four lanes, one design each.
# 2026-12-23 (PI: use the idle computing resources and the GPUs that nobody uses): the wait for all three CYC8G run B lanes is dropped. Two of them
# had ended, the third (p036, 4 threads) keeps its cores: 4 lanes x 6 threads + 4 = 28 <= 32, and wait_quota.sh in the lane guards the quota as before.
# Steps: refresh an outdated launch preflight of the four decks (a gate file may have changed since the build; a refused start would be read as
# "no checkpoint"), pick one GPU per lane, start the lanes in tmux. GPU choice: first a card with no compute process (order 3 5 4 1 6), otherwise a
# card with utilisation <= 25 % and less than 20 GB in use. Never GPU 0 (gpufe line) and never GPU 2 (resident model of another user).
# Safe to run again: a lane with its done file or a live session is not started again, and ops/f13fric_lane.sh never reruns a started step.
# usage: bash ops/f13fric_start.sh      log: platform human_study/al_v2/pilot_f13fric_lanes.log
cd "$(dirname "$(readlink -f "$0")")/.." || exit 1
EVO=$PWD; PLAT=/raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026; A=$PLAT/human_study/al_v2; LOG=$A/pilot_f13fric_lanes.log
stamp() { date '+%m-%d %H:%M'; }
LANES="A:p003 B:p048 C:p027 D:p115"; CARDS="3 5 4 1 6"
taken() { tmux list-sessions -F '#{session_name}' 2>/dev/null | grep -q "^biocage_f13fric_.*_gpu$1\$"; }     # taken by another lane of this study
cd $PLAT || exit 1
for it in $LANES; do
  p=${it#*:}
  ls -d $A/pilot_mu03G/${p}_gpu* > /dev/null 2>&1 && continue
  python3 -c "import sys; sys.path.insert(0, 'scripts/5_compute'); import h24_preflight as h; d = 'human_study/al_v2/pilot_mu03G/$p'; print('$p preflight valid' if h.valid(d) else '$p preflight refreshed: %s' % h.check(d)['ok'])" >> $LOG 2>&1
done
for it in $LANES; do
  L=${it%%:*}; p=${it#*:}
  ls $A/pilot_f13fric_lane_gpu*_$p.done > /dev/null 2>&1 && { echo "$(stamp) lane $L ($p) already done" >> $LOG; continue; }
  tmux has-session -t =biocage_f13fric_$L 2>/dev/null && { echo "$(stamp) lane $L ($p) session is alive" >> $LOG; continue; }
  while true; do
    g=""
    for c in $CARDS; do                                                        # pass 1: a card that nobody uses
      taken $c && continue
      [ -z "$(nvidia-smi -i $c --query-compute-apps=pid --format=csv,noheader 2>/dev/null)" ] && { g=$c; break; }
    done
    if [ -z "$g" ]; then
      for c in $CARDS; do                                                      # pass 2: a lightly used card
        taken $c && continue
        read u m <<< "$(nvidia-smi -i $c --query-gpu=utilization.gpu,memory.used --format=csv,noheader,nounits | tr -d ',')"
        [ "${u:-100}" -le 25 ] && [ "${m:-99999}" -lt 20000 ] && { g=$c; break; }
      done
    fi
    [ -n "$g" ] && break
    echo "$(stamp) lane $L ($p): no usable GPU of $CARDS, retry in 10 min" >> $LOG; sleep 600
  done
  echo "$(stamp) lane $L start on GPU $g: $p" >> $LOG
  tmux new-session -d -s biocage_f13fric_$L "cd '$EVO' && bash ops/f13fric_lane.sh $g $p"
  tmux new-session -d -s biocage_f13fric_${L}_gpu$g "while tmux has-session -t =biocage_f13fric_$L 2>/dev/null; do sleep 60; done"   # holds the GPU claim for the picker above
  sleep 90                                                                     # let this lane take its quota reservation and load its GPU before the next one picks
done
echo "$(stamp) F13FRIC START DONE" >> $LOG
