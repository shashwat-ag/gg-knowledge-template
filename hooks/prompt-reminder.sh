#!/bin/bash
# UserPromptSubmit hook: pointers to the notes the prompt names (service names, hosts, projects, PRs — from the
# notes' `aliases:`), then one reminder line. This text is re-sent every turn and not cached: keep it to a few lines.
INPUT=$(cat 2>/dev/null)
. "$(dirname "$0")/../tools/lib.sh"
printf '%s' "$INPUT" | python3 "$GG_KNOWLEDGE/tools/kb.py" aliases 2>/dev/null
# Per-session prompt counter for the automatic checkpoint (read by stop-sync.sh).
SID=$(printf '%s' "$INPUT" | python3 -c 'import json,sys
try: print(json.load(sys.stdin).get("session_id",""))
except Exception: print("")' 2>/dev/null)
if [ -n "$SID" ]; then
    mkdir -p "$GG_STATE/sessions" 2>/dev/null
    c=$(cat "$GG_STATE/sessions/$SID.prompts" 2>/dev/null || echo 0)
    echo $((c + 1)) > "$GG_STATE/sessions/$SID.prompts" 2>/dev/null
fi
exit 0
