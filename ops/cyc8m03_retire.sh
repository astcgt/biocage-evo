#!/bin/bash
# Retire a live cyc8m03_drive.sh driver whose last design was moved to lane GPU 6 (foreman 12-09 05:5x: cyc8m03_drive.sh 6 6 p111 p131).
# The live driver still holds the moved design in argv and cyc8m03_lane.sh has no live-run guard, so: when the driver's child is the
# lane of <kept> (the design before the moved one), kill -STOP the driver; when that child has exited, kill -KILL the driver and write
# the DONE marker of the shortened list (the one resume_all.sh now checks). Not needed after a server restart (resume_all relaunches
# the shortened list). If the moved design's lane is ever seen as the child, both are STOPped and an ALERT is logged (needs a person).
# usage: cyc8m03_retire.sh <driver pid> <kept design> <moved design>
L=/raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026/human_study/al_v2/pilot_cyc8m03/lanes.log
P=$1; K=$2; M=$3
stamp() { date '+%m-%d %H:%M'; }
read -r -a a < <(tr '\0' ' ' < /proc/$P/cmdline 2>/dev/null)
[[ "${a[1]}" == */cyc8m03_drive.sh && "${a[-1]}" == "$M" && "${a[-2]}" == "$K" ]] || { echo "$(stamp) pid $P is not a cyc8m03 driver ending in $K $M, exit"; exit 1; }
G=${a[2]}; C=${a[3]}; kept="${a[*]:4:${#a[@]}-5}"
zombie_or_gone() { [ ! -d /proc/$1 ] || grep -q '^State:.*Z' /proc/$1/status 2>/dev/null; }
echo "$(stamp) retire watcher: driver $P (GPU $G [$kept $M]); STOP at lane $K, retire after it"
while :; do
  [ -d /proc/$P ] || { echo "$(stamp) driver $P gone before retire, exit"; exit 1; }
  for c in $(pgrep -P $P); do
    ca=$(tr '\0' ' ' < /proc/$c/cmdline 2>/dev/null)
    case "$ca" in
      *"cyc8m03_lane.sh $G $C $K "*)
        kill -STOP $P && echo "$(stamp) lane $K running: kill -STOP driver $P"
        until zombie_or_gone $c; do sleep 30; done
        kill -KILL $P && echo "$(stamp) lane $K ended: kill -KILL driver $P ($M moved to lane GPU 6)"
        echo "$(stamp) LANE $G [$kept] DONE" >> $L
        exit 0;;
      *"cyc8m03_lane.sh $G $C $M "*)
        kill -STOP $P $c; echo "$(stamp) ALERT: driver $P reached moved design $M (lane pid $c); both STOPped, needs a person" | tee -a $L
        exit 2;;
    esac
  done
  sleep 5
done
