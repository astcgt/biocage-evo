#!/bin/bash
# After the CYC8G run B lanes (pre-registration results/method/e10/CYC8G_PREREGISTRATION.md, stage 2): the fixed follow-up steps in their order, each with a
# done marker so that nothing is run twice after a usage limit or a restart. The 2026-12-21 list was done by hand (7 steps); the estimator validation
# was left stale after it (h37 R23).
#   read   wait for "CYC8G LANE DONE" in the three run B lane logs, then ops/cyc8g_read.py (2 threads). Mechanical: the read program and its verdict
#          order were fixed before any read. Stops (marker read.blocked) when a lane session is gone without its done line.
#   post   only after the conclusion audit: CYC8G_CONCLUSION_AUDIT.md must be newer than cyc8g.json and pass `postflight --check`. Then: class
#          snapshot, ops/verdict_chain.sh, class diff, estimator validation (2 threads), capability scorecard (h33), QA check (h37 --quick).
# usage: bash ops/cyc8g_stage2_finish.sh read|post|status     markers + logs: platform human_study/al_v2/gap_1208/cyc8g_stage2/
cd "$(dirname "$0")/.." || exit 1
EVO=$PWD; PLAT=/raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026; G=$PLAT/human_study/al_v2/gap_1208; M=$G/cyc8g_stage2; mkdir -p $M
DESIGNS="p094 p110 p036"; AUD=results/method/e10/CYC8G_CONCLUSION_AUDIT.md; OUTJ=results/method/e10/cyc8g.json; CLS=results/method/split/comp_by_design_merged.json
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2
stamp() { date '+%m-%d %H:%M'; }
step() {  # step <name> <command...>: run once; marker <name>.done holds the end time; a failure writes <name>.failed and stops the script
  local n=$1; shift
  if [ -f $M/$n.done ]; then echo "$(stamp) $n: already done ($(cat $M/$n.done))"; return 0; fi
  echo "$(stamp) $n: start"; rm -f $M/$n.failed
  if "$@" > $M/$n.log 2>&1; then date '+%F %T' > $M/$n.done; echo "$(stamp) $n: done"; else echo "rc $? $(date '+%F %T')" > $M/$n.failed; echo "$(stamp) $n: FAILED (log $M/$n.log)"; exit 1; fi
}
classes() { python3 -c "import json,sys; d=json.load(open('$CLS')); [print(p, d[p].get('class')) for p in sorted(d)]"; }
case "$1" in
read)
  exec >> $M/finish.log 2>&1
  [ -f $M/read.done ] && { echo "$(stamp) read: already done"; exit 0; }
  while true; do
    n=0; gone=""
    for p in $DESIGNS; do
      if grep -q "CYC8G LANE DONE" $G/lane_cyc8g_${p}_B.log 2>/dev/null; then n=$((n+1)); elif ! tmux has-session -t =biocage_cyc8g_${p}_B 2>/dev/null; then gone="$gone $p"; fi
    done
    [ $n -eq 3 ] && break
    [ -n "$gone" ] && { echo "$(stamp) read: BLOCKED, lane session gone without its done line:$gone"; echo "$gone $(date '+%F %T')" > $M/read.blocked; exit 2; }
    sleep 300
  done
  rm -f $M/read.blocked; echo "$(stamp) read: the three run B lanes are done"
  step read python3 ops/cyc8g_read.py
  echo "$(stamp) READ DONE: next = stage-2 text in $AUD, postflight --check, then 'bash ops/cyc8g_stage2_finish.sh post'" ;;
post)
  [ -f $M/read.done ] || { echo "read is not done"; exit 1; }
  [ $AUD -nt $OUTJ ] || { echo "the conclusion audit $AUD is older than $OUTJ: write the stage-2 audit first"; exit 1; }
  postflight --check $AUD > $M/postflight_check.log 2>&1 || { echo "postflight --check did not pass (see $M/postflight_check.log): no chain run"; exit 1; }
  [ -f $M/classes_before.txt ] || classes > $M/classes_before.txt
  step chain bash ops/verdict_chain.sh
  classes > $M/classes_after.txt; diff $M/classes_before.txt $M/classes_after.txt > $M/class_diff.txt; echo "$(stamp) class changes: $(grep -c '^>' $M/class_diff.txt)"; cat $M/class_diff.txt
  step estimator python3 ops/surrogate_fit.py $(date '+%F')
  step scorecard python3 $PLAT/scripts/8_audit/h33_capability_audit.py
  step qa_quick python3 $PLAT/scripts/8_audit/h37_qa_check.py --quick
  sed -n '1p' $PLAT/human_study/qa/QA_STATUS.md; grep -E "FAIL|WARN" $PLAT/human_study/qa/QA_STATUS.md | cut -c1-240
  echo "$(stamp) POST DONE: next = class changes into DECISIONS.md, label cells (h33 reconfirm), full property tests, layer-B audit, commit" ;;
status)
  for n in read chain estimator scorecard qa_quick; do [ -f $M/$n.done ] && echo "$n done $(cat $M/$n.done)" || { [ -f $M/$n.failed ] && echo "$n FAILED $(cat $M/$n.failed)" || echo "$n to do"; }; done
  [ -f $M/read.blocked ] && echo "read BLOCKED: $(cat $M/read.blocked)"; for p in $DESIGNS; do echo "$p B: $(tail -n 1 $G/lane_cyc8g_${p}_B.log 2>/dev/null)"; done ;;
*) echo "usage: bash ops/cyc8g_stage2_finish.sh read|post|status"; exit 2 ;;
esac
