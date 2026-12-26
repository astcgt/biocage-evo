#!/bin/bash
# Pending item 98 option A, step 2: the official tables are rebuilt with the round-2 sets in the official chain programs. Kept in a program so
# that the step does not depend on a session and the official tables are never left changed and uncommitted.
#
#   run     each gate stops with an alert file (run.alert) that says what state it left:
#             1 results/method, the chain programs and the three platform documents of the recount equal their commit; the programs are those
#               the forecast was made with (sha256 list beside the forecast). Untracked files of ANOTHER study under results/method (the
#               FOREIGN list below: read products of ARVAR and CYC24, the window read-outs of ARVAR under results/method/muramp among
#               them) are accepted, named in the log, never moved and never committed, also when they appear while the run is under way
#             2 the kept forecast tree is there and its class list holds the expected number of designs
#             3 `bash ops/verdict_chain_full.sh 3 2` (two passes, cache watcher inside), exit 0
#             4 `python3 ops/chain_tree_diff.py <forecast tree> . --expect-forecast`: no file differs from the forecast (but clock-time and
#               duration fields, the absolute path of the tree, and the commit a read-out names beside the content hash of its program),
#               no file of the forecast is absent, no file is new that the forecast does not hold (but the FOREIGN files), the class lists
#               are the same. A TRACKED file of another study (its registration) may differ from the forecast, which is older than its
#               newest amendment; the run itself must not have changed it (checked against the commit before the comparison)
#             5 the recount of the platform (scripts/8_audit/h63_recount_after_chain.py --apply): the count cells DIV-03, DIV-07, DIV-04 and
#               OBS-10 and the class counts in the documents follow the new tables. Without it the commit hook refuses gate 6 (quality rule
#               R5: the documents would quote the class counts of the tables before; found in a walk in a clone, 2026-12-26 12:25)
#             6 commit of the files of the run (the changed tables, the new files of the run, docs/DECISIONS.md; an explicit list, written to
#               commit_files.txt), then the commit of the three platform documents the recount wrote
#           When gate 3, 4, 5 or 6 is not met: the tracked tables are put back from the commit, new files of the run are moved to the marker
#           folder (reversible), the recount is undone (its own entries only), and run.alert says whether all of that worked. When the tables
#           are committed and the platform commit is refused, the tables stay and platform_commit.alert is written. Nothing is pushed.
#           Whether the tables are committed is asked of git (the head is the commit of this run), not of a marker: a stop that arrives
#           while the commit and its hook run, or a tree that is not clean after the commit, never undoes the recount of committed tables.
#           A stop from outside (TERM, INT, HUP) ends the chain of gate 3, restores in the same way and writes run.alert. A stop that cannot
#           be caught (KILL, a machine restart) leaves run.started without run.done: the NEXT call restores, writes run.alert and starts
#           nothing. While a run or one of its children is alive a second call does nothing (run.lock).
#   status  the markers.
# It never calls a read program of a registered study. Left for a session after RUN DONE: push, the capability cells marked stale, a cell
# the recount left for a judgement (it never sets a cell to pass), usage limit R21, the friction-demand document, the round-2 sets in the
# platform's design-field check, the full quality check.
# usage (from the platform root, behind a placeholder of 6 threads):
#   bash scripts/5_compute/run_after_hold.sh biocage_chain98_live 6 <log> "cd <this repository> && bash ops/chain98_live.sh run"
# Test hooks (environment): CHAIN98_PLAT (platform root), CHAIN98_MARK (marker folder), CHAIN98_FORECAST (forecast tree), CHAIN98_NOCOMMIT=1
# (gate 6 prints the commit commands and does not run them), CHAIN98_PASSES (default 2), CHAIN98_RUN (a stand-in command for the full chain
# of gate 3, for a walk of the gates in a clone), CHAIN98_RECOUNT (a stand-in command for the recount of gate 5).
cd "$(dirname "$0")/.." || exit 1
EVO=$PWD; PLAT=${CHAIN98_PLAT:-/raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026}
G=$PLAT/human_study/al_v2/gap_1208; M=${CHAIN98_MARK:-$G/chain98_live}; FC=${CHAIN98_FORECAST:-$G/chain98_dry_1226/forecast_tree/biocage-evo}
PASSES=${CHAIN98_PASSES:-2}; NDES=185; CPID=""; RESTORED=""
mkdir -p "$M"
PROGS=(ops/fric_compare.py ops/e07_batch.py ops/replicate_agreement.py ops/fric_compression.py ops/collect_split.py ops/mu_req_field.py ops/shortcut_consistency.py
       ops/obs01_batch.py ops/slipout_sheet.py ops/verdict_chain.sh ops/verdict_chain_full.sh ops/chain_tree_diff.py ops/div04_bias.py methods common docs/DECISIONS.md)
PDOCS=(human_study/DECISIONS.md human_study/platform_capabilities.json human_study/CAPABILITY_SCORECARD.md)
NOTE="正式判定鏈納入第二輪案例集（待決第 98 題甲；ops/chain98_live.sh）"
PMSG="Count cells and class counts after the official rerun of item 98 (written by scripts/8_audit/h63_recount_after_chain.py at the rerun): DIV-03, DIV-07, DIV-04, OBS-10 recounted from the new tables; scorecard written"
# FOREIGN: files under results/method that belong to another study and may appear at any time (a lane that ends, its one read). They are
# not in the forecast. Untracked ones are accepted at gate 1 and gate 4, left where they are by a restore, and not in the commit of gate 6.
FOREIGN=(results/method/e10/CYC24_PREREGISTRATION.md 'results/method/e10/cyc24/*' results/method/e10/cyc24.json results/method/e10/CYC24_CONCLUSION_AUDIT.md
         results/method/fric/ARVAR_PREREGISTRATION.md 'results/method/fric/arvar*' results/method/fric/ARVAR_CONCLUSION_AUDIT.md
         'results/method/muramp/pilot_arvarr__*')   # ops/arvar_read.py writes one read-out a window there (its starter runs the read when the lane ends)
MSG="Official tables after pending item 98 option A: the official chain reads the round-2 sets (ops/verdict_chain_full.sh, two passes). Made by ops/chain98_live.sh; equal to the forecast from a copied tree by ops/chain_tree_diff.py --expect-forecast (class lists the same; a file differs only in a time field, in the path of the tree or in the commit field of a new read-out, or it is named beforehand as a file of another study)"   # text corrected 2026-12-26 17:47 (audit D-20261226-159): the commit b2ae7b0 of 15:56 still carries the old wording "no file differs but in time fields and the path of the tree"; that run had 1,420 files that differ in the commit field only and 2 named files
stamp() { date '+%F %T'; }
say() { echo "$(stamp) $*" | tee -a "$M/run.log"; }
alert() { echo "$(stamp) $*" > "$M/run.alert"; say "ALERT $*"; }
stage() { echo "$*" > "$M/run.stage"; }
foreign() { local g; for g in "${FOREIGN[@]}"; do [[ $1 == $g ]] && return 0; done; return 1; }
changes() { git status --porcelain -uall -- "$@"; }
dirty() {   # every difference from the commit under results/method and the chain programs, but untracked files of another study
  changes results/method "${PROGS[@]}" | while IFS= read -r l; do [ "${l:0:2}" = '??' ] && foreign "${l:3}" && continue; echo "$l"; done
}
pdirty() { git -C "$PLAT" status --porcelain -- "${PDOCS[@]}" 2>/dev/null; }
foreign_changed() { changes results/method | grep -v '^??' | while IFS= read -r l; do foreign "${l:3}" && echo "${l:3}"; done; }   # tracked files of another study that differ from the commit
run_files() {   # the files of the run, one path a line: changed tables, new files that are not of another study, the decision record of this repository
  changes results/method | while IFS= read -r l; do foreign "${l:3}" && continue; echo "${l:3}"; done
  [ -n "$(changes docs/DECISIONS.md)" ] && echo docs/DECISIONS.md
}
tables_committed() {   # asked of git: is the head the commit of the tables that gate 6 of THIS run made?
  [ -f "$M/head_before_commit.txt" ] && [ "$(git rev-parse HEAD 2>/dev/null)" != "$(cat "$M/head_before_commit.txt")" ] && [ "$(git log -1 --format=%B 2>/dev/null | head -1)" = "$(printf '%s\n' "$MSG" | head -1)" ]
}
after_commit_alert() {   # after_commit_alert <what happened>: the tables stay, nothing is put back, the recount is not undone
  stage "tables committed"
  echo "$(stamp) $1 after the commit of the tables ($(git log --oneline -1 | cut -c1-12)): the tables stay committed and the recount is not undone; the platform documents of the recount may be written and not committed: ${PDOCS[*]}" > "$M/platform_commit.alert"
  say "ALERT $1 after the commit of the tables; see platform_commit.alert"
}
restore() {   # back to the committed tables; sets RESTORED to what happened; returns 1 when something could not be put back
  local bad=0 l f left pleft why=""
  git reset -q -- results/method docs/DECISIONS.md >> "$M/run.log" 2>&1   # a stop inside gate 6 can leave the files of the run staged; the working files are not touched by this
  if [ -f "$M/h63_backup/h63_backup.json" ]; then
    python3 "$PLAT/scripts/8_audit/h63_recount_after_chain.py" --undo "$M/h63_backup" >> "$M/run.log" 2>&1 || { bad=1; why="$why the undo of the recount left a document as it is (changed by someone after the recount, or its entry not found: the line of h63 in run.log names it);"; }
    mv "$M/h63_backup" "$M/h63_backup_undone_$(date +%H%M%S)"
  fi
  changes results/method | grep -v '^??' | sed 's/^...//' | while IFS= read -r f; do foreign "$f" || echo "$f"; done > "$M/restore_tracked.txt"
  l=$(foreign_changed | tr '\n' ' '); [ -z "$l" ] || { bad=1; why="$why a tracked file of another study differs from its commit and is left as it is ($l);"; say "restore: left as it is, a tracked file of another study: $l"; }
  [ -s "$M/restore_tracked.txt" ] && { git checkout -q HEAD --pathspec-from-file="$M/restore_tracked.txt" >> "$M/run.log" 2>&1 || { bad=1; why="$why git could not put back the tracked tables;"; }; }
  while IFS= read -r l; do f=${l:3}
    if foreign "$f"; then say "restore: left in place, a file of another study: $f"; continue; fi
    mkdir -p "$M/unexpected_new/$(dirname "$f")" && mv "$f" "$M/unexpected_new/$f" || { bad=1; why="$why a new file of the run could not be moved ($f);"; }
  done < <(changes results/method | grep '^??')
  left=$(dirty | wc -l); pleft=$(pdirty | wc -l)
  if [ $bad = 0 ] && [ "$left" = 0 ] && [ "$pleft" = 0 ]; then RESTORED="restored: the tables and the documents of the recount equal their commit again (new files of the run moved to $M/unexpected_new)"; say "$RESTORED"; return 0; fi
  RESTORED="RESTORE NOT COMPLETE:$why $left lines of difference left under results/method and the chain programs, $pleft in the platform documents (git status in both repositories; $M/run.log)"; say "$RESTORED"; return 1
}
on_stop() {   # a stop from outside that can be caught
  trap '' TERM INT HUP
  local at; at=$(cat "$M/run.stage" 2>/dev/null)
  if [ -n "$CPID" ]; then kill -TERM -- "-$CPID" 2>/dev/null; for _ in $(seq 20); do kill -0 -- "-$CPID" 2>/dev/null || break; sleep 1; done; kill -KILL -- "-$CPID" 2>/dev/null; fi
  if [ "$at" = "tables committed" ] || tables_committed; then after_commit_alert "stopped from outside (signal $1)"; alert "stopped from outside (signal $1) after the commit of the tables (see platform_commit.alert); nothing was put back"; exit 3; fi
  restore; alert "stopped from outside (signal $1) at: ${at:-before gate 1}. $RESTORED"; exit 3
}
child() {   # child <command...>: in its own process group, so that a stop from outside can end all of it; its output goes to run.log
  setsid "$@" >> "$M/run.log" 2>&1 & CPID=$!
  wait $CPID; local rc=$?; CPID=""; return $rc
}
case "$1" in
run)
  exec 8> "$M/run.lock"; flock -n 8 || { echo "$(stamp) another run of this program, or a child of it, is alive ($M/run.lock): nothing done" | tee -a "$M/run.log"; exit 3; }
  [ -f "$M/run.done" ] && { say "run is already done"; exit 0; }
  [ -f "$M/run.alert" ] && { say "an alert of an earlier run stands ($M/run.alert): a session must read it first"; exit 3; }
  if [ -f "$M/run.started" ]; then   # an earlier run ended without a word (a stop that cannot be caught); nothing of it is alive, this call holds the lock
    at=$(cat "$M/run.stage" 2>/dev/null); say "an earlier run ($(cat "$M/run.started")) ended without run.done and without an alert, at: ${at:-unknown}"
    if [ "$at" = "tables committed" ] || tables_committed; then after_commit_alert "an earlier run ended without a word"; alert "an earlier run ended without a word after the commit of the tables (see platform_commit.alert); nothing started"
    else restore; alert "an earlier run ended without a word at: ${at:-unknown}. $RESTORED. Nothing started"; fi
    mv "$M/run.started" "$M/run.started_ended_without_a_word_$(date +%H%M%S)"; exit 3
  fi
  say "RUN START (forecast tree $FC; passes $PASSES)"; stage "gate 1"; rm -f "$M/head_before_commit.txt"
  d=$(dirty); [ -z "$d" ] || { alert "gate 1: results/method or a chain program differs from the commit: $(echo "$d" | head -3 | tr '\n' ' '). Nothing was changed"; exit 3; }
  d=$(changes results/method | grep '^?? "'); [ -z "$d" ] || { alert "gate 1: a file name under results/method needs quoting; this program does not handle it: $d. Nothing was changed"; exit 3; }
  d=$(pdirty); [ -z "$d" ] || { alert "gate 1: a platform document the recount writes differs from its commit: $(echo "$d" | head -3 | tr '\n' ' '). Nothing was changed"; exit 3; }
  [ -f "$PLAT/scripts/8_audit/h63_recount_after_chain.py" ] || [ -n "$CHAIN98_RECOUNT" ] || { alert "gate 1: the recount program of the platform is absent (scripts/8_audit/h63_recount_after_chain.py). Nothing was changed"; exit 3; }
  changes results/method | sed -n 's/^?? //p' > "$M/foreign_at_start.txt"; [ -s "$M/foreign_at_start.txt" ] && say "files of another study under results/method, left alone: $(tr '\n' ' ' < "$M/foreign_at_start.txt")"
  n=$(python3 -c "import json,re; d=json.load(open('$FC/results/method/split/comp_by_design_merged.json')); print(sum(1 for k in d if re.match(r'^p\d{3}$', k)))" 2>/dev/null)
  [ "$n" = "$NDES" ] && [ -f "$FC/../programs_sha256.txt" ] || { alert "gate 2: the forecast tree or its program list is absent, or it holds ${n:-no} designs, not $NDES ($FC). Nothing was changed"; exit 3; }
  ( cd "$EVO" && sha256sum -c --quiet "$FC/../programs_sha256.txt" ) >> "$M/run.log" 2>&1 || { alert "gate 1: a chain program is not the one the forecast was made with ($FC/../programs_sha256.txt). Nothing was changed"; exit 3; }
  say "gates 1 and 2 met"
  trap 'on_stop TERM' TERM; trap 'on_stop INT' INT; trap 'on_stop HUP' HUP
  stamp > "$M/run.started"; stage "gate 3 (the full chain)"
  if [ -n "$CHAIN98_RUN" ]; then say "gate 3 runs the stand-in: $CHAIN98_RUN"; child bash -c "$CHAIN98_RUN"; rc=$?
  else child bash ops/verdict_chain_full.sh 3 "$PASSES"; rc=$?; fi
  [ "$rc" = 0 ] || { restore; alert "gate 3: the full chain ended with exit $rc (results/method/verdict_chain_full.log). $RESTORED"; exit 3; }
  say "gate 3 met"; stage "gate 4 (comparison with the forecast)"
  d=$(foreign_changed | tr '\n' ' '); [ -z "$d" ] || { restore; alert "gate 4: a tracked file of another study changed while the run was under way ($d). $RESTORED"; exit 3; }
  a=(); for g in "${FOREIGN[@]}"; do a+=(--allow-only-in-b "$g" --allow-differs "$g"); done
  python3 ops/chain_tree_diff.py "$FC" . --json "$M/live_vs_forecast.json" --expect-forecast "${a[@]}" > "$M/live_vs_forecast.txt" 2>&1; rc=$?
  tail -1 "$M/live_vs_forecast.txt" | tee -a "$M/run.log"
  [ "$rc" = 0 ] || { mkdir -p "$M/not_the_forecast"; cp -a results/method/split/comp_by_design_merged.json results/method/split/verdict_lists_merged.json results/method/fric/compare.json "$M/not_the_forecast/" 2>/dev/null
                     restore; alert "gate 4: the tables of the run are not the forecast ($M/live_vs_forecast.txt). $RESTORED"; exit 3; }
  say "gate 4 met"; stage "gate 5 (recount)"
  if [ -n "$CHAIN98_RECOUNT" ]; then say "gate 5 runs the stand-in: $CHAIN98_RECOUNT"; bash -c "$CHAIN98_RECOUNT" >> "$M/run.log" 2>&1; rc=$?
  else python3 "$PLAT/scripts/8_audit/h63_recount_after_chain.py" --note "$NOTE" --apply --backup "$M/h63_backup" >> "$M/run.log" 2>&1; rc=$?; fi
  [ "$rc" = 0 ] || [ "$rc" = 4 ] || { restore; alert "gate 5: the recount of the count cells ended with exit $rc ($M/run.log). $RESTORED"; exit 3; }
  [ "$rc" = 4 ] && { echo "$(stamp) the recount left a cell for a judgement (see the newest entry of the platform decisions record)" > "$M/cell_to_judge.note"; say "the recount left a cell for a judgement"; }
  say "gate 5 met"; stage "gate 6 (commit of the tables)"
  run_files > "$M/commit_files.txt"; say "gate 6: $(wc -l < "$M/commit_files.txt") files of the run ($M/commit_files.txt)"
  if [ "${CHAIN98_NOCOMMIT:-0}" = 1 ]; then say "gate 6 skipped by CHAIN98_NOCOMMIT: git add --pathspec-from-file=commit_files.txt && git commit -m <message> --pathspec-from-file=commit_files.txt; then the platform documents"
  else
    git rev-parse HEAD > "$M/head_before_commit.txt"
    git add --pathspec-from-file="$M/commit_files.txt" >> "$M/run.log" 2>&1 && git commit -q -m "$MSG" --pathspec-from-file="$M/commit_files.txt" >> "$M/run.log" 2>&1; rc=$?
    if ! tables_committed; then restore; alert "gate 6: the commit of the tables was not made (exit $rc; see $M/run.log). $RESTORED"; exit 3; fi
    stage "tables committed"
    d=$(dirty); [ -z "$d" ] || { after_commit_alert "gate 6: the tree is not clean"; alert "gate 6: the tables are committed ($(git log --oneline -1 | cut -c1-12)) and results/method or a chain program differs from that commit: $(echo "$d" | head -3 | tr '\n' ' '). Nothing was put back and the recount is not undone (see platform_commit.alert)"; exit 3; }
    say "gate 6 met: $(git log --oneline -1 | cut -c1-60)"
    if git -C "$PLAT" rev-parse --git-dir > /dev/null 2>&1; then
      git -C "$PLAT" add -- "${PDOCS[@]}" >> "$M/run.log" 2>&1 && git -C "$PLAT" commit -q -m "$PMSG" -- "${PDOCS[@]}" >> "$M/run.log" 2>&1; rc=$?
      if [ "$rc" = 0 ] && [ -z "$(pdirty)" ]; then say "platform documents committed: $(git -C "$PLAT" log --oneline -1 | cut -c1-60)"
      else echo "$(stamp) the tables are committed; the commit of the platform documents ended with exit $rc: ${PDOCS[*]} are changed and not committed" > "$M/platform_commit.alert"; say "ALERT platform commit (exit $rc); the tables stay committed"; fi
    else say "the platform root is not a git tree: its three documents are left as written"; fi
  fi
  trap '' TERM INT HUP; stamp > "$M/run.done"; rm -f "$M/run.started"; stage "done"; say "RUN DONE"
  ;;
status)
  for f in run.done run.alert run.started run.stage platform_commit.alert cell_to_judge.note; do [ -f "$M/$f" ] && echo "$f: $(cat "$M/$f")" || echo "$f: absent"; done
  tail -5 "$M/run.log" 2>/dev/null
  ;;
*) sed -n '2,30p' "$0"; exit 2;;
esac
