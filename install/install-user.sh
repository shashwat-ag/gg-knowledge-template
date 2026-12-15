#!/bin/bash
# Install the knowledge hooks at USER level (~/.claude/settings.json) so sessions started in subfolders of a wired
# workspace (repo checkouts, project dirs) also get them. The hooks act only under the given roots and skip any
# project dir that is itself wired (see hooks/user-level.sh).
#
# Usage: install-user.sh --roots <dir[:dir...]>
# Also links the /learn skill into ~/.claude/skills and keeps session transcripts ~10 years instead of 30 days
# (they are the searchable conversation record: `tools/kb.py recall`). Idempotent; backs up settings first.

set -euo pipefail
KNOW="$(cd "$(dirname "$0")/.." && pwd)"
ROOTS=""
while [ $# -gt 0 ]; do
    case "$1" in
        --roots) ROOTS="$2"; shift ;;
        *) echo "unknown option $1" >&2; exit 1 ;;
    esac; shift
done
[ -n "$ROOTS" ] || { echo "usage: install-user.sh --roots <dir[:dir...]>" >&2; exit 1; }
chmod +x "$KNOW"/hooks/*.sh

mkdir -p "$HOME/.claude/skills"
t="$HOME/.claude/skills/learn"
if [ -L "$t" ] || [ ! -e "$t" ]; then ln -sfn "$KNOW/skills/learn/" "$t"; else echo "skip: $t exists and is not a symlink"; fi

SF="$HOME/.claude/settings.json"
[ -f "$SF" ] && cp -p "$SF" "$SF.bak-$(date +%Y%m%d-%H%M%S)"
python3 - "$SF" "$KNOW" "$ROOTS" <<'PY'
import json, os, sys
sf, know, roots = sys.argv[1:4]
cfg = json.load(open(sf)) if os.path.exists(sf) and os.path.getsize(sf) else {}
cfg.setdefault("env", {}).update({"GG_KNOWLEDGE": know, "GG_ROOTS": roots})
hooks = cfg.setdefault("hooks", {})
U = os.path.join(know, "hooks", "user-level.sh")
def add(event, arg, timeout):
    cmd = f"{U} {arg}"
    groups = hooks.setdefault(event, [])
    if any(h.get("command") == cmd for g in groups for h in g.get("hooks", [])): return
    groups.append({"hooks": [{"type": "command", "command": cmd, "timeout": timeout}]})
add("SessionStart", "session-start", 90)
add("UserPromptSubmit", "prompt-reminder", 5)
add("Stop", "stop-sync", 60)
add("SessionEnd", "stop-sync", 60)
allow = cfg.setdefault("permissions", {}).setdefault("allow", [])
for w in [f"Bash({know}/hooks/knowledge-sync.sh:*)", f"Bash(git -C {know} add:*)", f"Bash(git -C {know} commit:*)",
          f"Bash(git -C {know} status:*)", f"Bash(git -C {know} diff:*)", f"Bash(git -C {know} log:*)",
          f"Bash(python3 {know}/tools/kb.py:*)"]:
    if w not in allow: allow.append(w)
if cfg.get("cleanupPeriodDays", 30) < 3650:
    cfg["cleanupPeriodDays"] = 3650
json.dump(cfg, open(sf, "w"), indent=2); open(sf, "a").write("\n")
print(f"updated {sf} (roots={roots})")
PY
