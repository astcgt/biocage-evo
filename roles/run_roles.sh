#!/bin/bash
# Run one round of the independent roles (headless Claude, one process each, own permissions). usage: roles/run_roles.sh <round> <role...>
cd "$(dirname "$0")/.."
R=$(printf "r%04d" "$1"); shift
MODEL=$(python -c "import json; print(json.load(open('roles/role_runner.local.json'))['first_round_models']['roles'])" 2>/dev/null)   # the model name is in the local file, which is not tracked (PI 2026-12-23, pending item 89 (c))
[ -n "$MODEL" ] || { echo "roles/role_runner.local.json has no first_round_models.roles: no role started"; exit 1; }
mkdir -p work/board/$R
for role in "$@"; do
  [ -f work/board/$R/$role.json ] && { echo "$role $R already done"; continue; }
  mkdir -p work/agents/$role work/board/$R
  # PI 2026-10-27: full tool permissions for every role. Independence comes from separate processes, separate folders
  # (work/agents/<role>/) and the governance rules, not from tool limits; each role pushes its own goal to the limit.
  allow=(Bash Read Write Edit Glob Grep WebSearch WebFetch NotebookEdit)
  prompt="$(cat roles/prompts/common.md roles/prompts/$role.md)
Round: $R. Start now."
  ( CUDA_VISIBLE_DEVICES=$(python -c "import json;print(json.load(open('config.json'))['gpu'])") claude -p "$prompt" --model $MODEL --allowed-tools "${allow[@]}" --output-format json --add-dir "$(python -c "import json;print(json.load(open('config.json'))['febio_src'])")" \
      > work/agents/$role/$R.session.json 2> work/agents/$role/$R.err
    echo "$(date -Is) $role $R exit $?" >> work/agents/rounds.log ) &
done
wait
