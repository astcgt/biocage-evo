#!/bin/bash
# One foreman pass (headless agent, own process, full tools). Called by ops/evo_daemon.sh every 60 min; skips if one is running.
cd "$(dirname "$0")/.."
bash ops/service_check.sh   # 2026-12-09 (PI): hourly service check, also when the agent pass below cannot run
ps -u "$(id -u)" -o args | grep -q "^claude -p You are the FOREMAN" && exit 0
mkdir -p work/agents/foreman; ts=$(date +%Y%m%d_%H%M)
MODEL=$(python -c "import json; print(json.load(open('roles/role_runner.local.json'))['first_round_models']['foreman'])" 2>/dev/null)   # the model name is in the local file, which is not tracked (PI 2026-12-23, pending item 89 (c))
[ -n "$MODEL" ] || { echo "$(date -Is) foreman not started: roles/role_runner.local.json has no first_round_models.foreman" >> work/agents/rounds.log; exit 1; }
claude -p "$(cat roles/prompts/foreman.md)" --model "$MODEL" \
  --allowed-tools Bash Read Write Edit Glob Grep --output-format json \
  --add-dir "/raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026" \
  > work/agents/foreman/$ts.session.json 2> work/agents/foreman/$ts.err
echo "$(date -Is) foreman exit $?" >> work/agents/rounds.log
