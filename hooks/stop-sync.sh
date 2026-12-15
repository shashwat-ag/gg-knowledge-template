#!/bin/bash
# Stop / SessionEnd hook: commit leftover knowledge edits and push.
# On a conflict or a suspected secret (exit 4 from knowledge-sync), a Stop hook blocks once (exit 2) so Claude
# fixes it in the same session; if it is already continuing from this hook, it only reports.
# Whole body is parsed before it runs: a pull that rewrites this file mid-run cannot corrupt execution.
__gg_main() {
INPUT=$(cat 2>/dev/null)
HERE="$(cd "$(dirname "$0")" && pwd)"
GG_SESSION_ID=$(printf '%s' "$INPUT" | python3 -c 'import json,sys
try: print(json.load(sys.stdin).get("session_id",""))
except Exception: print("")' 2>/dev/null)
out=$(GG_SESSION_ID="$GG_SESSION_ID" "$HERE/knowledge-sync.sh" push 2>&1); rc=$?
active=$(printf '%s' "$INPUT" | python3 -c 'import json,sys
try: print(str(json.load(sys.stdin).get("stop_hook_active", False)).lower())
except Exception: print("false")' 2>/dev/null)
event=$(printf '%s' "$INPUT" | python3 -c 'import json,sys
try: print(json.load(sys.stdin).get("hook_event_name",""))
except Exception: print("")' 2>/dev/null)
if [ "$rc" -eq 4 ] && [ "$event" = "Stop" ] && [ "$active" != "true" ]; then
    echo "$out" >&2
    exit 2
fi
[ -n "$out" ] && echo "$out" >&2

# Background capture: every
# GG_EXTRACT_PROMPTS prompts or GG_EXTRACT_MB of transcript growth, run plugin/bin/kb_extract.py DETACHED over the new
# part of the transcript; it writes inbox/ fragments for the curator. Never blocks the session.
if [ "$event" = "Stop" ] || [ "$event" = "SessionEnd" ]; then
    . "$HERE/../tools/lib.sh"
    read -r SID TP < <(printf '%s' "$INPUT" | python3 -c 'import json,sys
try:
    d=json.load(sys.stdin); print(d.get("session_id","") or "-", d.get("transcript_path","") or "-")
except Exception: print("- -")' 2>/dev/null)
    if [ -n "$SID" ] && [ "$SID" != "-" ] && [ -f "$TP" ]; then
        S="$GG_STATE/sessions"; mkdir -p "$S" 2>/dev/null
        p=$(cat "$S/$SID.prompts" 2>/dev/null || echo 0)
        b=$(stat -c %s "$TP" 2>/dev/null || stat -f %z "$TP" 2>/dev/null || echo 0)
        read -r lp lb < <(cat "$S/$SID.extract" 2>/dev/null || echo "0 0")
        dp=$((p - ${lp:-0})); db=$(( (b - ${lb:-0}) / 1048576 ))
        if [ "$event" = "SessionEnd" ] || [ "$dp" -ge "${GG_EXTRACT_PROMPTS:-6}" ] || [ "$db" -ge "${GG_EXTRACT_MB:-2}" ]; then
            echo "$p $b" > "$S/$SID.extract"
            mkdir -p "$GG_STATE/extract"
            ( GG_KNOWLEDGE="$GG_KNOWLEDGE" GG_STATE="$GG_STATE" nohup python3 "$GG_KNOWLEDGE/plugin/bin/kb_extract.py" \
                --transcript "$TP" --session "$SID" --repo "$GG_KNOWLEDGE" >> "$GG_STATE/extract/extract.log" 2>&1 < /dev/null & )
        fi
    fi
fi
exit 0
}
__gg_main "$@"; exit $?
