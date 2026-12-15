#!/bin/bash
# Wire this knowledge repo into a Claude Code workspace (the folder you start `claude` in).
#
# Usage: install/install.sh <workspace-dir> [--settings settings.json|settings.local.json]
#
# - adds the knowledge hooks (sync at start/end, per-prompt pointers, background capture) and env to
#   <ws>/.claude/<settings file> (default settings.local.json: personal, not checked in)
# - links skills/* into <ws>/.claude/skills and contracts/*.md into <ws>/.claude/rules (path-scoped rules)
# - links kb-capture / kb-search / kb-curate / kb-curate-run into ~/.local/bin
# - creates machine-local state in <ws>/.claude/gg/ (never committed)
# Idempotent: identical hook entries are not duplicated, existing non-symlink skills/rules are left alone and
# reported, and the settings file is backed up before it is changed. Prints the CLAUDE.md import line at the end.

set -euo pipefail
WS="${1:?usage: install.sh <workspace-dir> [--settings FILE]}"; shift
WS="$(cd "$WS" && pwd)"
KNOW="$(cd "$(dirname "$0")/.." && pwd)"
SETTINGS=settings.local.json
while [ $# -gt 0 ]; do
    case "$1" in
        --settings) SETTINGS="$2"; shift ;;
        *) echo "unknown option $1" >&2; exit 1 ;;
    esac; shift
done

command -v python3 >/dev/null || { echo "python3 is required" >&2; exit 1; }
command -v claude >/dev/null || echo "warning: 'claude' is not on PATH; the curator and the background extractor need it"

chmod +x "$KNOW"/hooks/*.sh "$KNOW"/hooks/git/pre-commit "$KNOW"/plugin/bin/kb-* "$KNOW"/install/*.sh
mkdir -p "$WS/.claude/skills" "$WS/.claude/rules" "$WS/.claude/gg" "$HOME/.local/bin"
git -C "$KNOW" config core.hooksPath hooks/git

for d in "$KNOW"/skills/*/; do
    n=$(basename "$d"); t="$WS/.claude/skills/$n"
    if [ -L "$t" ] || [ ! -e "$t" ]; then ln -sfn "$d" "$t"; else echo "skip skill $n: $t exists and is not a symlink"; fi
done
for f in "$KNOW"/contracts/*.md; do
    [ -e "$f" ] || continue
    n=$(basename "$f"); [ "$n" = README.md ] && continue
    t="$WS/.claude/rules/gg-$n"
    if [ -L "$t" ] || [ ! -e "$t" ]; then ln -sfn "$f" "$t"; else echo "skip rule $n: $t exists"; fi
done
for b in kb-capture kb-search kb-curate kb-curate-run; do
    t="$HOME/.local/bin/$b"
    if [ -L "$t" ] || [ ! -e "$t" ]; then ln -sfn "$KNOW/plugin/bin/$b" "$t"; else echo "skip $t: exists and is not a symlink"; fi
done

SF="$WS/.claude/$SETTINGS"
[ -f "$SF" ] && cp -p "$SF" "$SF.bak-$(date +%Y%m%d-%H%M%S)"
python3 - "$SF" "$KNOW" "$WS" <<'PY'
import json, os, sys
sf, know, ws = sys.argv[1:4]
cfg = json.load(open(sf)) if os.path.exists(sf) and os.path.getsize(sf) else {}
cfg.setdefault("env", {}).update({"GG_KNOWLEDGE": know, "GG_WORKSPACE": ws})
hooks = cfg.setdefault("hooks", {})
def add(event, cmd, timeout, matcher=None):
    groups = hooks.setdefault(event, [])
    if any(h.get("command") == cmd for g in groups for h in g.get("hooks", [])):
        return
    g = {"hooks": [{"type": "command", "command": cmd, "timeout": timeout}]}
    if matcher: g["matcher"] = matcher
    groups.append(g)
H = os.path.join(know, "hooks")
add("SessionStart", f"{H}/session-start.sh", 90)
add("UserPromptSubmit", f"{H}/prompt-reminder.sh", 5)
add("Stop", f"{H}/stop-sync.sh", 60)
add("SessionEnd", f"{H}/stop-sync.sh", 60)
allow = cfg.setdefault("permissions", {}).setdefault("allow", [])
for w in [f"Bash({H}/knowledge-sync.sh:*)", f"Bash(git -C {know} add:*)", f"Bash(git -C {know} commit:*)",
          f"Bash(git -C {know} status:*)", f"Bash(git -C {know} diff:*)", f"Bash(git -C {know} log:*)",
          f"Bash(python3 {know}/tools/kb.py:*)", "Bash(kb-search:*)", "Bash(kb-capture:*)"]:
    if w not in allow: allow.append(w)
json.dump(cfg, open(sf, "w"), indent=2); open(sf, "a").write("\n")
print(f"updated {sf}")
PY

case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) echo "note: add ~/.local/bin to your PATH so kb-search / kb-capture work";; esac
echo
echo "Next:"
echo "  1. Add this line to $WS/CLAUDE.md (or CLAUDE.local.md):   @$KNOW/KNOWLEDGE.md"
echo "  2. Install the plugin (note guard, review gate, reader agents):"
echo "       claude plugin marketplace add $KNOW"
echo "       claude plugin install gg@gg"
echo "  3. Optional: install/install-user.sh --roots <dir> so sessions started in subfolders get the hooks too"
