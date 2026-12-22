#!/bin/bash
# Scan before a push of this (private) repository.
# What: lists tracked files, unpushed commit messages and unpushed authors that carry a tool trace.
# Why:  the repository has one contributor; no tool name, no temporary tool path, no co-author line may reach the remote.
# How:  one fixed exemption (project lead, 2026-12-22): the folder name of the working directory inside an absolute
#       path (the path component "<tool name>-work/") is a machine path, not a trace; it is removed before matching.
#       The two public repositories do not have this exemption (they use harness/scan_gate.sh).
# Exit code 0 = nothing listed, 1 = something listed (do not push).
cd "$(dirname "$0")/.." || exit 2
PAT='cl[a]ude|anthr[o]pic|co-auth[o]red|generated w[i]th|/tmp/cl'
EX='cl[a]ude-work/'
bad=0
hits=$(git grep -IiE "$PAT" -- . ':!publish/scan_private.sh' | sed -E "s#$EX##g" | grep -iE "$PAT" | cut -c1-160)
[ -n "$hits" ] && { echo "tracked files:"; echo "$hits" | head -40; bad=1; }
msg=$(git log origin/main..HEAD --format=%B | sed -E "s#$EX##g" | grep -icE "$PAT")
[ "$msg" != 0 ] && { echo "unpushed commit messages with a trace: $msg"; bad=1; }
who=$(git log origin/main..HEAD --format='%an|%cn' | sort -u | grep -vc '^austonliuyi|austonliuyi$')
[ "$who" != 0 ] && { echo "unpushed commits with another author or committer: $who"; bad=1; }
[ $bad = 0 ] && echo "scan clean ($(git rev-list --count origin/main..HEAD) unpushed commits)"
exit $bad
