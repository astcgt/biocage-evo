#!/bin/bash
# Hourly service check (PI 2026-12-09: the watchdog itself is now watched). Called by roles/run_foreman.sh BEFORE the foreman's
# agent pass, so it runs every hour even when that pass cannot start (usage limit, CLI error).
# 1. Watchdog h23: if its process is gone, ops/resume_daemons.sh starts it again (the watchdog then brings back the scheduler,
#    the GPU sampler and the preflight daemon within 5 min). This is the only service this script restarts.
# 2. Every other resident service is only checked; a missing one gives an ALERT line (the foreman reads it and acts).
# Log: work/ops/services.log, one line per run: "OK" or "ALERT <missing services>", plus a "restarted" line when it acted.
# usage: bash ops/service_check.sh
cd "$(dirname "$0")/.." || exit 1
export USER="${USER:-$(id -un)}"
LOG=work/ops/services.log; stamp() { date '+%m-%d %H:%M:%S'; }
alive() { pgrep -u "$USER" -f "$1" > /dev/null; }
if ! alive 'scripts/5_compute/h23_watchdog\.py'; then
  bash ops/resume_daemons.sh; sleep 5
  if alive 'scripts/5_compute/h23_watchdog\.py'; then echo "$(stamp) restarted watchdog h23 (process was gone)" >> $LOG
  else echo "$(stamp) ALERT watchdog h23 did not start (see platform human_study/watchdog.err)" >> $LOG; fi
fi
miss=()
for s in 'watchdog h23|scripts/5_compute/h23_watchdog\.py' 'scheduler h19|scripts/5_compute/h19_scheduler\.py' \
         'preflight daemon h24|h24_preflight\.py --daemon' 'GPU sampler|gpu_sampler\.py' 'QA loop h37|h37_qa_check\.py --daemon' \
         'core pinning|ops/febio_pin\.sh' 'evo keepalive|ops/activity_keepalive\.py' 'evo daemon|ops/evo_daemon\.sh' \
         'account keepalive|account_keepalive\.py'; do
  name=${s%%|*}; pat=${s#*|}
  alive "$pat" || miss+=("$name")
done
# account keepalive: alive is not enough, its status file must be fresh (rewritten every 120 s)
st=/raid/jupyter-alz.ee09/.local/state/account-keepalive/status.json
age=$(( $(date +%s) - $(stat -c %Y "$st" 2>/dev/null || echo 0) )); [ $age -le 600 ] || miss+=("account keepalive status ${age}s old")
if [ ${#miss[@]} -eq 0 ]; then echo "$(stamp) OK" >> $LOG; else echo "$(stamp) ALERT missing: ${miss[*]}" >> $LOG; fi
