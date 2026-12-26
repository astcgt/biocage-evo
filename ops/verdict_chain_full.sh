#!/bin/bash
# The whole official sequence after friction runs or tied runs were added to a set that the chain reads (2026-12-26, PI pending item 98 option A):
#   1 fric_compare.py        friction rows and friction verdicts (reads the tied merge of the LAST chain run for its tied columns)
#   2 e07_batch.py           interface shear per window
#   3 replicate_agreement.py over the sets of REPL below (the official list; one place)
#   4 verdict_chain.sh       the fixed order after the friction comparison (compression under friction, classes, field table, ..., slip-out sheet)
# Why more than one pass: step 1 takes the tied source of each friction row from the tied merge that step 4 of the run BEFORE wrote. When a
# set joins the chain (the round-2 sets on 2026-12-26: p159 pools with p086, p100 and p142, p158 with p122) the first pass still names the old
# source in 84 friction rows; the second pass names the new one. Found 2026-12-26 by comparing a one-pass forecast with the other line's mirror
# tree. So the sequence is run PASSES times (default 2); a caller that needs proof of the end state compares two successive passes
# (ops/chain_tree_diff.py --expect-equal).
# The cache watcher: while the sequence reads plot files for the first time their pages fill the account's file cache, and the shared
# scheduler's running pools count active file cache as used memory (pending item 99), so other projects' jobs wait. Every 60 s the watcher
# drops the cached pages of the plot files of the sets in CHAIN_WATCH_SETS (the files are not touched). It is a child of this program and
# ends with it. CHAIN_WATCH_SETS="" turns it off.
# usage: bash ops/verdict_chain_full.sh [workers=3] [passes=2]      log: results/method/verdict_chain_full.log (appended)
# exit: 0 all passes done; 10+k = step k of some pass ended with a non-zero exit (the passes after it are not run)
cd "$(dirname "$0")/.." || exit 1
EVO=$PWD; W=${1:-3}; PASSES=${2:-2}; LOG=results/method/verdict_chain_full.log
AL=${CHAIN_AL:-$EVO/../biocage_simulation_test_oct2026/human_study/al_v2}
REPL="physio_fric5r physio_relGr pilot_mu03r pilot_mu03Gr pilot_g56Gr pilot_g56Grdt pilot_mu03_r2GrN"
WATCH_SETS=${CHAIN_WATCH_SETS-r2_tied_split r2_tied_split_b r2_tied_split_c pilot_mu03_r2GrN}
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2
say() { echo "$(date '+%F %T') $*" | tee -a $LOG; }

watch_cache() {
  local tmp; tmp=$(mktemp)
  while :; do
    for s in $WATCH_SETS; do [ -d "$AL/$s" ] && find -L "$AL/$s" -name '*.xplt' 2>/dev/null; done | xargs -r fincore --bytes --noheadings 2>/dev/null | awk '$1>0{print $NF}' > "$tmp"
    n=$(wc -l < "$tmp"); [ "$n" -gt 0 ] && xargs -r -a "$tmp" vmtouch -e -q 2>/dev/null
    echo "$(date '+%F %T') cache watcher: dropped the cached pages of $n plot files" >> "$EVO/$LOG"
    sleep 60
  done
}
WP=""
if [ -n "$WATCH_SETS" ] && command -v fincore > /dev/null && command -v vmtouch > /dev/null; then watch_cache & WP=$!; fi
end() { [ -n "$WP" ] && kill "$WP" 2>/dev/null; }
trap end EXIT

step() { local k=$1; shift; local t0; t0=$(date +%s); "$@" >> $LOG 2>&1; local rc=$?; say "pass $p step $k ($2) rc $rc $(( $(date +%s) - t0 )) s"; return $rc; }
say "FULL CHAIN START workers $W passes $PASSES watcher ${WP:-off}"
for p in $(seq 1 "$PASSES"); do
  step 1 python3 ops/fric_compare.py "$W" || { say "FULL CHAIN STOPPED pass $p step 1"; exit 11; }
  step 2 python3 ops/e07_batch.py "$W" || { say "FULL CHAIN STOPPED pass $p step 2"; exit 12; }
  step 3 python3 ops/replicate_agreement.py $REPL || { say "FULL CHAIN STOPPED pass $p step 3"; exit 13; }
  step 4 bash ops/verdict_chain.sh "$W" || { say "FULL CHAIN STOPPED pass $p step 4"; exit 14; }
done
say "FULL CHAIN DONE passes $PASSES"
