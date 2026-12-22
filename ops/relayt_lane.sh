#!/bin/bash
# RELAYT lane (pre-registration results/method/e10/RELAYT_PREREGISTRATION.md; PI pending item 82, option A): trial of the relay mechanism on p094.
# Case built by ops/relayt_build.py: platform human_study/al_v2/pilot_relayT/p094 (run A's own insertion checkpoint, copied).
# Order: (1) wait until the three MURAMPG lanes have their cards (MURAMPG START DONE), so this trial never takes a card or cores before them;
#        (2) wait for a card with no compute process (order 3 5 4 1 6; never GPU 0 or GPU 2; not the card of an F13FRIC, p131 or MURAMPG lane
#            that has not ended); the card is kept in <platform>/human_study/al_v2/gap_1208/relayt_gpu; placeholder in the shared scheduler;
#        (3) leg T1 (cycle 1, checkpoint at the end; cap 12 h);
#        (4) leg T2 (cycles 2 and 3 and the hold, from the T1 checkpoint, appends to the small insertion plot file; cap 24 h);
#        (5) leg T2b ONLY if T2 ended before its first converged step (same input, appends to T1's plot file; cap 24 h).
# ONE start per leg (ops/relay_run.py refuses a second start); a leg that was started and has no end record is marked interrupted and NOT rerun.
# usage: tmux new-session -d -s biocage_relayt "cd <evo> && bash ops/relayt_lane.sh"
# log: platform human_study/al_v2/gap_1208/lane_relayt.log     last line: RELAYT LANE DONE
EVO="$(dirname "$(readlink -f "$0")")/.."; EVO="$(readlink -f "$EVO")"
cd "$EVO/../biocage_simulation_test_oct2026" || exit 1
A=human_study/al_v2; G=$A/gap_1208; CD=$A/pilot_relayT/p094; C=6; S=biocage_relayt
exec >> $G/lane_relayt.log 2>&1
stamp() { date '+%m-%d %H:%M'; }
done_lane() { echo "$(stamp) RELAYT LANE DONE"; exit 0; }
[ -f $CD/relay_legs.json ] || { echo "$(stamp) the trial case is not built (ops/relayt_build.py): nothing run"; echo "$(stamp) RELAYT LANE STOPPED"; exit 0; }
pick() {
  local c f p busy
  for c in 3 5 4 1 6; do
    busy=""
    for f in 3:p003 5:p048 4:p027 1:p115; do [ "${f%%:*}" = "$c" ] && [ ! -f $A/pilot_f13fric_lane_gpu${c}_${f##*:}.done ] && busy=1; done
    for f in A B; do [ "$(cat $G/cyc8g3_gpu_$f 2>/dev/null)" = "$c" ] && ! grep -q "CYC8G LANE DONE" $G/lane_cyc8g_p131_$f.log 2>/dev/null && busy=1; done
    for p in p094 p110 p036; do [ "$(cat $G/murampg_gpu_$p 2>/dev/null)" = "$c" ] && ! grep -q "MURAMPG LANE DONE $p" $A/pilot_murampGr_lane_$p.log 2>/dev/null && busy=1; done
    [ -n "$busy" ] && continue
    [ -z "$(nvidia-smi -i $c --query-compute-apps=pid --format=csv,noheader 2>/dev/null)" ] && { echo $c; return; }
  done
}
leg() {   # leg <name> <cap seconds> [plot file] -> 0 normal end with a checkpoint; 1 error end, cap or no checkpoint; 2 never started; 3 interrupted earlier
  local L=$1 CAP=$2 PL=$3 rc tries=0
  if [ ! -f $CD/resources_$L.json ]; then
    if [ -f $CD/started_at_$L ]; then echo "$(stamp) leg $L was started and has no end record: interrupted, NOT rerun"; touch $CD/INTERRUPTED_not_rerun_$L; return 3; fi
    while :; do
      bash scripts/5_compute/wait_quota.sh $C; echo "$(stamp) leg $L start on GPU $GPU"
      timeout -s TERM $CAP python3 "$EVO/ops/relay_run.py" $CD $GPU $C $L $PL; rc=$?
      [ -f $CD/started_at_$L ] && break
      tries=$((tries+1)); echo "$(stamp) leg $L not started (exit $rc, refused before the start): retry $tries of 36 in 10 min"
      [ $tries -ge 36 ] && { echo "$(stamp) leg $L gave up: never started"; touch $CD/NOT_STARTED_$L; return 2; }
      python3 -c "import sys; sys.path.insert(0, 'scripts/5_compute'); import h24_preflight as h; h.valid('$CD') or print('preflight refreshed', h.check('$CD')['ok'])"
      sleep 600
    done
    if [ $rc -eq 124 ]; then
      for q in $(pgrep -u "$(id -u)" -x febio4); do [ "$(readlink /proc/$q/cwd)" = "$PWD/$CD/w_$L" ] && kill $q; done
      echo "$(stamp) leg $L stopped at its time cap"; touch $CD/TIME_CAP_$L
    fi
    echo "$(stamp) leg $L ended (exit $rc): $(tr -d '\n ' < $CD/resources_$L.json 2>/dev/null | cut -c1-200)"
  fi
  [ -f $CD/resources_$L.json ] && grep -q '"normal": true' $CD/resources_$L.json && grep -q '"dump_ok": true' $CD/resources_$L.json && [ ! -f $CD/TIME_CAP_$L ] && return 0
  return 1
}
until grep -q "MURAMPG START DONE" $G/murampg_start.log 2>/dev/null; do sleep 300; done
GPU=$(cat $G/relayt_gpu 2>/dev/null)
while [ -z "$GPU" ]; do GPU=$(pick); [ -n "$GPU" ] || sleep 300; done
[ -f $G/relayt_gpu ] || { echo $GPU > $G/relayt_gpu; echo "$(stamp) card $GPU taken"; }
# placeholder at every start of the lane (a placeholder ends with its tmux session, so a lane started again after a server restart has none)
gpusched add --res cpu --threads $C --ram 64 --project biocage --name hold_$S --cmd "bash scripts/5_compute/gpusched_hold.sh $S" > /dev/null 2>&1
leg T1 43200 || { echo "$(stamp) leg T1 has no normal end with a checkpoint: the relay mechanism is not shown; T2 not run"; done_lane; }
grep -q '"archive_unchanged": true' $CD/resources_T1.json || { echo "$(stamp) the checkpoint T1 started from was changed by the run: T2 not run"; done_lane; }
leg T2 86400; r2=$?
if [ $r2 -ne 0 ] && [ -f $CD/resources_T2.json ] && grep -q '"n_converged": 0,' $CD/resources_T2.json && [ ! -f $CD/TIME_CAP_T2 ]; then
  echo "$(stamp) leg T2 ended before its first converged step: leg T2b (the same input, appends to the plot file of T1)"
  leg T2b 86400 $CD/w_T1/case.xplt
fi
done_lane
