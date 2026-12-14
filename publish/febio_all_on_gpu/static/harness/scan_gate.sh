#!/bin/bash
# Push gate: scans the files of HEAD, every line added by the commits to be pushed and their messages, and pushes only when nothing is found.
# A scan that lists anything stops the push (a scan whose output is only read by eye does not).
# usage: harness/scan_gate.sh <remote> <branch>          extra patterns: SCAN_EXTRA='regex' (extended, case-insensitive)
set -u
REMOTE=${1:?remote}; BRANCH=${2:?branch}; cd "$(git rev-parse --show-toplevel)" || exit 2
# patterns are written with a character class so that this file does not match itself
PAT='/r[a]id/|/t[m]p/|co-auth[o]red|generated w[i]th|[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z.]+'
[ -n "${SCAN_EXTRA:-}" ] && PAT="$PAT|$SCAN_EXTRA"
git fetch -q "$REMOTE" 2>/dev/null                              # range against the current remote state
HITS=$(git grep -n -I -i -E "$PAT" HEAD -- . | grep -v -E 'git@github\.com|git@hf\.co')
RANGE=$(git rev-parse -q --verify "$REMOTE/$BRANCH" >/dev/null && echo "$REMOTE/$BRANCH..HEAD" || echo HEAD)
MSG=$(git log --format='%H %B' "$RANGE" | grep -i -E "$PAT")
ADDED=$(git log -p --format='commit %h' "$RANGE" | grep -E '^(commit |\+)' | grep -v '^+++' | grep -i -E "$PAT" | grep -v -E 'git@github\.com|git@hf\.co')   # lines added by any commit in the range, also ones deleted later
AUTH=$(git log --format='%an <%ae>' "$RANGE" | sort -u)
echo "authors in $RANGE:"; echo "$AUTH"
if [ -n "$HITS$MSG$ADDED" ]; then echo "SCAN HITS - push stopped:"; echo "$HITS"; echo "$MSG"; echo "$ADDED"; exit 1; fi
git push "$REMOTE" "$BRANCH"
