#!/bin/bash
# One-shot release of the kill -STOPped live G1 driver (foreman 11-22 18:1x). G1 (drive_mu03r_e.sh G 1 ... p084 p088 p097) would
# otherwise start h51 windows of p088 / p097 while lanes G3_p088 / G0 still run them (h51 has no live-window guard). Once both lanes
# print their DONE marker and no h51 run of p088 / p097 is live: kill -CONT <pid>; G1 then skips both via done markers and prints DONE,
# which the live pilot_mu03/finish_e.sh waits for. Not needed after a server restart (resume_all relaunches G1 without p088 / p097).
# usage: g1_release.sh <G1 driver pid>
L=/raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026/human_study/al_v2/pilot_mu03; P=$1
tr '\0' ' ' < /proc/$P/cmdline 2>/dev/null | grep -q 'drive_mu03r_e.sh G 1 ' || { echo "$(date '+%m-%d %H:%M') pid $P is not the G1 driver, exit"; exit 1; }
until grep -q 'MU03R_E G lane 0 DONE' $L/drive_e_G0.log 2>/dev/null && grep -q 'MU03R_E G lane 3 DONE' $L/drive_e_G3_p088.log 2>/dev/null && \
      ! pgrep -u "$USER" -f 'h51_relG_fallback.py run .* p0(88|97):' >/dev/null; do
  [ -d /proc/$P ] || { echo "$(date '+%m-%d %H:%M') G1 driver $P gone, exit"; exit 1; }
  sleep 120
done
kill -CONT $P && echo "$(date '+%m-%d %H:%M') G0 + G3_p088 DONE: kill -CONT $P (G1 driver released)"
