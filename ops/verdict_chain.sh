#!/bin/bash
# The verdict chain after the friction comparison, in its fixed order (2026-12-13). Each step runs only if the step before it ended with exit 0.
#   1 fric_compression.py   compression under real friction per friction design (collect_split needs it: PI pending item 33 (b))
#   2 collect_split.py      merged tied verdicts and classes (stops on a stored read-out older than its read program: item 34 (c))
#   3 mu_req_field.py       one row per design: required friction coefficient
#   4 shortcut_consistency.py
#   5 obs01_batch.py
#   6 fric_compression.py   again: its comparison fields (peak_tied, friction_minus_tied, false_fail_candidates) read the tied merge that step 2 has just written.
#                           Without this step they lag one chain run behind. The gate field 'holds' does not depend on the tied merge; the chain checks that it is unchanged.
#   7 slipout_sheet.py      the per-design slip-out sheet (reads verdicts.json and the merged classes; QA D-20261218-20: it was left stale after the G56 switch-over)
# Upstream, when friction runs were added: fric_compare.py, e07_batch.py, replicate_agreement.py (not run here).
# usage: bash ops/verdict_chain.sh [workers=3]     log: results/method/verdict_chain.log (appended)
cd "$(dirname "$0")/.." || exit 1
W=${1:-3}; LOG=results/method/verdict_chain.log
echo "$(date '+%m-%d %H:%M') CHAIN START" >> $LOG
HOLDS='import json,sys; print(json.dumps({p: d.get("holds") for p, d in sorted(json.load(open("results/method/fric/compression_under_friction.json"))["designs"].items())}))'
python3 ops/fric_compression.py 2 >> $LOG 2>&1 && h1=$(python3 -c "$HOLDS") && python3 ops/collect_split.py $W >> $LOG 2>&1 && python3 ops/mu_req_field.py >> $LOG 2>&1 && \
python3 ops/shortcut_consistency.py >> $LOG 2>&1 && python3 ops/obs01_batch.py 2 >> $LOG 2>&1 && python3 ops/fric_compression.py 2 >> $LOG 2>&1 && h6=$(python3 -c "$HOLDS") && \
python3 ops/slipout_sheet.py >> $LOG 2>&1 && \
{ [ "$h1" = "$h6" ] || { echo "HOLDS CHANGED between step 1 and step 6: the verdicts of step 2 used another record. Run the chain again." >> $LOG; false; }; }
rc=$?; echo "$(date '+%m-%d %H:%M') CHAIN DONE rc=$rc" >> $LOG; exit $rc
