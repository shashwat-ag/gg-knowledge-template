#!/bin/bash
# SessionStart hook: pull the knowledge repo, regenerate the index and the digest, link new skills, and print a short
# pointer for the session. stdout goes into Claude's context, so it stays a few lines (large hook output is cut to a
# preview). Always exits 0.
# source=compact (context was just summarised): ask the session to capture decisions made before the compaction.
# The whole body is parsed before it runs, so a pull that rewrites this file mid-run cannot corrupt execution.
__gg_main() {

INPUT=$(cat 2>/dev/null)
HERE="$(cd "$(dirname "$0")" && pwd)"
. "$HERE/../tools/lib.sh"
SOURCE=$(printf '%s' "$INPUT" | python3 -c 'import json,sys
try: print(json.load(sys.stdin).get("source",""))
except Exception: print("")' 2>/dev/null)

"$HERE/knowledge-sync.sh" pull

# The now/ guard (hooks/git/pre-commit) runs on every commit in this clone, whoever makes it.
[ "$(git -C "$GG_KNOWLEDGE" config core.hooksPath)" = hooks/git ] || git -C "$GG_KNOWLEDGE" config core.hooksPath hooks/git

# Generated, never committed: the note index and the launch digest (now/DIGEST.md).
python3 "$GG_KNOWLEDGE/tools/kb.py" index >/dev/null 2>&1
python3 "$GG_KNOWLEDGE/tools/gen_digest.py" "$GG_KNOWLEDGE" >/dev/null 2>&1

if [ "$SOURCE" = compact ]; then
    echo "[gg-knowledge] Context was just compacted. Capture any user decision or correction from before the compaction with kb-capture now (the background extractor covers the rest). Verify in code before telling the user anything."
    exit 0
fi

# New skills in the knowledge repo reach every wired workspace: link the ones missing (only where the gg skills are
# already linked; never replaces anything).
SK="$GG_WORKSPACE/.claude/skills"
if [ -L "$SK/learn" ]; then
    for d in "$GG_KNOWLEDGE"/skills/*/; do
        n=$(basename "$d")
        if [ ! -e "$SK/$n" ] && [ ! -L "$SK/$n" ]; then
            ln -s "$d" "$SK/$n" 2>/dev/null && echo "[gg-knowledge] linked new skill /$n into $SK"
        fi
    done
fi

# Fragments waiting for the curator.
n=$(ls "$GG_KNOWLEDGE/inbox/"*.md 2>/dev/null | grep -vc curation-log)
[ "${n:-0}" -gt 0 ] && echo "[gg-knowledge] $n fragment(s) in inbox/ not yet curated (kb-search includes them)."
echo "[gg-knowledge] Loaded: KNOWLEDGE.md, principles/, now/DIGEST.md. Find notes with kb-search; capture with kb-capture (shared notes: curator only). Knowledge is a map: check the code before telling the user."
exit 0
}
__gg_main "$@"; exit $?
