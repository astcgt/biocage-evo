#!/bin/bash
# MURAMPG (pre-registration results/method/fric/MURAMPG_PREREGISTRATION.md): start three lanes, one pass-list design each, with ops/murampg_lane.sh.
# Order of this starter: (1) wait until run A of p131 (CYC8G3) has started or its lane has ended, so that the ramp lanes never take its card or its
# cores first; (2) per lane, wait for a card with no compute process (order 3 5 4 1 6; never GPU 0 or GPU 2; not a card of the two p131 runs;
# not a card taken by another lane of this study; not the card of an F13FRIC lane that has not ended); (3) start the lane in tmux and register its placeholder in the shared scheduler
# (scripts/5_compute/gpusched_hold.sh). wait_quota.sh inside the lane guards the 32-core quota before every FEBio start.
# The chosen card is kept in <platform>/human_study/al_v2/gap_1208/murampg_gpu_<design>, so a restart uses the same one. Safe to run again.
# usage: bash ops/murampg_start.sh      log: platform human_study/al_v2/gap_1208/murampg_start.log     last line: MURAMPG START DONE
cd "$(dirname "$(readlink -f "$0")")/.." || exit 1
EVO=$PWD; PLAT=/raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026; A=$PLAT/human_study/al_v2; G=$A/gap_1208; LOG=$G/murampg_start.log
stamp() { date '+%m-%d %H:%M'; }
until grep -q "started on GPU\|CYC8G LANE DONE" $G/lane_cyc8g_p131_A.log 2>/dev/null; do sleep 120; done
echo "$(stamp) p131 run A has started or ended: the ramp lanes may start" >> $LOG
pick() {
  local c f busy
  for c in 3 5 4 1 6; do
    busy=""; for f in $G/cyc8g3_gpu_A $G/cyc8g3_gpu_B $G/murampg_gpu_p???; do [ -f "$f" ] && [ "$(cat $f)" = "$c" ] && busy=1; done
    # 2026-12-23 04:5x, before any lane start: an F13FRIC lane keeps its card until its done file exists; between two of its windows the card shows no
    # compute process for some minutes, and a ramp lane must not take it then (two runs on one card slow both and the 6-hour window cap counts wall time).
    for f in 3:p003 5:p048 4:p027 1:p115; do [ "${f%%:*}" = "$c" ] && [ ! -f $A/pilot_f13fric_lane_gpu${c}_${f##*:}.done ] && busy=1; done
    [ -n "$busy" ] && continue
    [ -z "$(nvidia-smi -i $c --query-compute-apps=pid --format=csv,noheader 2>/dev/null)" ] && { echo $c; return; }
  done
}
cd $PLAT || exit 1
for p in p094 p110 p036; do
  s=biocage_murampg_$p
  grep -q "MURAMPG LANE DONE $p" $A/pilot_murampGr_lane_$p.log 2>/dev/null && { echo "$(stamp) $p lane already done" >> $LOG; continue; }
  tmux has-session -t "=$s" 2>/dev/null && { echo "$(stamp) $p lane session is alive" >> $LOG; continue; }
  if ! ls -d $A/pilot_murampG/${p}_gpu* > /dev/null 2>&1; then
    python3 -c "import sys; sys.path.insert(0, 'scripts/5_compute'); import h24_preflight as h; d = 'human_study/al_v2/pilot_murampG/$p'; print('$p preflight valid' if h.valid(d) else '$p preflight refreshed: %s' % h.check(d)['ok'])" >> $LOG 2>&1
  fi
  g=$(cat $G/murampg_gpu_$p 2>/dev/null)
  while [ -z "$g" ]; do g=$(pick); [ -n "$g" ] || sleep 300; done
  echo $g > $G/murampg_gpu_$p
  tmux new-session -d -s $s "cd '$EVO' && bash ops/murampg_lane.sh $g $p"
  gpusched add --res cpu --threads 6 --ram 64 --project biocage --name hold_$s --cmd "bash scripts/5_compute/gpusched_hold.sh $s" > /dev/null 2>&1
  echo "$(stamp) $p lane started on GPU $g" >> $LOG
  sleep 120                                                                    # let this lane take its quota reservation and load its card before the next pick
done
echo "$(stamp) MURAMPG START DONE" >> $LOG
