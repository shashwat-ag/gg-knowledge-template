#!/bin/bash
# User-level (~/.claude/settings.json) entry point for the knowledge hooks, so sessions started in a SUBFOLDER of a
# wired workspace (a repo checkout, a project dir) get the same hooks. Claude Code does not inherit .claude/settings
# from parent directories; CLAUDE.md files it does inherit.
#
# Usage: user-level.sh <session-start|prompt-reminder|stop-sync>
# Acts only when the session's project dir is under one of $GG_ROOTS (colon-separated). Does nothing when the project
# dir itself is wired (its own .claude/settings*.json already runs the hooks), so nothing runs twice.
# The whole body is parsed before it runs, so a pull that rewrites this file mid-run cannot corrupt execution.
__gg_main() {
INPUT=$(cat 2>/dev/null)
KIND="${1:-}"
HERE="$(cd "$(dirname "$0")" && pwd)"
PROJ="${CLAUDE_PROJECT_DIR:-}"
if [ -z "$PROJ" ]; then
    PROJ=$(printf '%s' "$INPUT" | python3 -c 'import json,sys
try: print(json.load(sys.stdin).get("cwd",""))
except Exception: print("")' 2>/dev/null)
fi
[ -n "$PROJ" ] || PROJ="$PWD"

inside=0
IFS=: read -r -a roots <<< "${GG_ROOTS:-}"
for r in "${roots[@]}"; do
    [ -n "$r" ] || continue
    case "$PROJ/" in "${r%/}"/*) inside=1 ;; esac
done
[ "$inside" = 1 ] || exit 0

wired() { grep -qs "$GG_KNOWLEDGE/hooks/" "$1/.claude/settings.local.json" "$1/.claude/settings.json"; }
wired "$PROJ" && exit 0

ws=""; d="$PROJ"
while [ "$d" != "/" ] && [ -n "$d" ]; do
    d=$(dirname "$d")
    if wired "$d"; then ws="$d"; break; fi
done
if [ -n "$ws" ]; then export GG_WORKSPACE="$ws"; else export GG_WORKSPACE="$PROJ"; fi

case "$KIND" in
    session-start)   printf '%s' "$INPUT" | "$HERE/session-start.sh" ;;
    prompt-reminder) printf '%s' "$INPUT" | "$HERE/prompt-reminder.sh" ;;
    stop-sync)       printf '%s' "$INPUT" | "$HERE/stop-sync.sh" ;;
    *) echo "user-level.sh: unknown hook '$KIND'" >&2; exit 0 ;;
esac
}
__gg_main "$@"; exit $?
