#!/usr/bin/env python3
"""PostToolUse (Edit|Write|MultiEdit|NotebookEdit): remember which gg-knowledge files THIS session wrote, so the Stop
sync commits only those (never another session's half-finished work).
Writes ~/.gg-state/sessions/<session_id>.paths (one repo-relative path per line)."""
import json, os, sys

PLUGIN = os.environ.get("CLAUDE_PLUGIN_ROOT") or os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
GG = os.path.realpath(os.environ.get("GG_KNOWLEDGE") or os.path.dirname(PLUGIN))


def main():
    d = json.load(sys.stdin)
    ti = d.get("tool_input") or {}
    p = ti.get("file_path") or ti.get("notebook_path") or ""
    sid = d.get("session_id") or ""
    if not p or not sid:
        return 0
    rp = os.path.realpath(p)
    if not rp.startswith(GG + os.sep):
        return 0
    s = os.path.expanduser("~/.gg-state/sessions"); os.makedirs(s, exist_ok=True)
    with open(os.path.join(s, sid + ".paths"), "a") as f:
        f.write(os.path.relpath(rp, GG) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
