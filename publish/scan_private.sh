#!/bin/bash
# Scan before a push of this (private) repository.
# What: lists the lines added by the unpushed commits, their messages and their authors when they carry a tool trace.
#       Files already on the remote are counted for information only (last line); they do not change the exit code.
# Why:  the repository has one contributor; no tool name, no temporary tool path, no co-author line may reach the remote.
# How:  one fixed exemption (project lead, 2026-12-22): the folder name of the working directory inside an absolute
#       path (the path component "<tool name>-work/") is a machine path, not a trace; it is removed before matching.
#       The two public repositories do not have this exemption (they use harness/scan_gate.sh).
# Exit code 0 = nothing listed, 1 = something listed (do not push).
cd "$(dirname "$0")/.." || exit 2
PAT='cl[a]ude|anthr[o]pic|co-auth[o]red|generated w[i]th|/tmp/cl'
EX='cl[a]ude-work/'
bad=0
hits=$(git diff origin/main..HEAD -- . ':!publish/scan_private.sh' | grep '^+' | sed -E "s#$EX##g" | grep -iE "$PAT" | cut -c1-160)
[ -n "$hits" ] && { echo "lines added by the unpushed commits:"; echo "$hits" | head -40; bad=1; }
msg=$(git log origin/main..HEAD --format=%B | sed -E "s#$EX##g" | grep -icE "$PAT")
[ "$msg" != 0 ] && { echo "unpushed commit messages with a trace: $msg"; bad=1; }
who=$(git log origin/main..HEAD --format='%an|%cn' | sort -u | grep -vc '^austonliuyi|austonliuyi$')
[ "$who" != 0 ] && { echo "unpushed commits with another author or committer: $who"; bad=1; }
echo "for information, tracked files with a trace already in the tree (by top folder): $(git grep -IilE "$PAT" -- . ':!publish/scan_private.sh' | xargs -r grep -IilE "$(echo "$PAT" | sed 's/^/(/;s/$/)/')" 2>/dev/null | while read f; do sed -E "s#$EX##g" "$f" | grep -qiE "$PAT" && echo "${f%%/*}"; done | sort | uniq -c | tr '\n' ' ')"
[ $bad = 0 ] && echo "scan clean ($(git rev-list --count origin/main..HEAD) unpushed commits)"
exit $bad
