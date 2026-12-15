#!/usr/bin/env python3
"""PreToolUse guard (Edit|Write|MultiEdit|NotebookEdit): shared knowledge notes have ONE writer, the curator.

Sessions may: create new files anywhere; edit files under inbox/, projects/<p>/ (a project's own working docs), evals/,
plugin/, tools/, hooks/, skills/. Editing an EXISTING shared note (devices/, findings/, library/, reference/, now/,
principles/, conventions/, contracts/, KNOWLEDGE.md, top-level READMEs) is blocked with exit 2 and a pointer to
`kb-capture`. The curator applies its edits in Python, not through these tools, so it is not affected.
"""
import json, os, sys

PLUGIN = os.environ.get("CLAUDE_PLUGIN_ROOT") or os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
GG = os.path.realpath(os.environ.get("GG_KNOWLEDGE") or os.path.dirname(PLUGIN))
SHARED = ("devices/", "findings/", "library/", "reference/", "now/", "principles/", "conventions/", "contracts/")
SHARED_FILES = {"KNOWLEDGE.md"}


def main():
    d = json.load(sys.stdin)
    if d.get("tool_name") not in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        return 0
    ti = d.get("tool_input") or {}
    p = ti.get("file_path") or ti.get("notebook_path") or ""
    if not p:
        return 0
    rp = os.path.realpath(p)
    if not rp.startswith(GG + os.sep):
        return 0
    rel = os.path.relpath(rp, GG)
    if not os.path.exists(rp):
        return 0                       # new files are fine
    if rel in SHARED_FILES or rel.startswith(SHARED):
        print(f"gg-knowledge: {rel} is a shared note — only the curator edits it (one writer per page). Capture the "
              f"fact instead: `kb-capture --kind fact|decision|correction|finding|procedure|state|dead-end "
              f"--source user|code|env|log|session|agent --title '...' --about {rel}` with the text on stdin. "
              f"The curator merges it (kb-curate) and `kb-search` finds it in inbox/ meanwhile.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
