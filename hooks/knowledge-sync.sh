#!/bin/bash
# Sync the gg-knowledge clone with GitHub.
#   knowledge-sync.sh pull     fetch + rebase onto origin (keeps local edits via autostash)
#   knowledge-sync.sh push     secret-scan, commit any uncommitted knowledge edits, rebase, push
#   knowledge-sync.sh status   one-line summary
# Exit codes: 0 ok / nothing to do, 3 offline or remote error (retry later), 4 conflict or secret found (needs attention).
# All output is short and meant for Claude's context.
# Whole body is parsed before it runs: a pull that rewrites this file mid-run cannot corrupt execution.
__gg_main() {

set -uo pipefail
guard_msg=""
push_exit() { [ -n "$guard_msg" ] && exit 4; exit "$1"; }   # a held-back now/ file always reports 4 (Stop hook blocks once)
. "$(dirname "$0")/../tools/lib.sh"
cd "$GG_KNOWLEDGE" 2>/dev/null || { echo "[gg-knowledge] clone not found at $GG_KNOWLEDGE"; exit 3; }

# Never hang a hook: bounded network for both ssh and https remotes.
export GIT_SSH_COMMAND="${GIT_SSH_COMMAND:-ssh -o ConnectTimeout=10 -o BatchMode=yes}"
export GIT_TERMINAL_PROMPT=0
G() { git -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=15 "$@"; }
HOST=$(hostname -s 2>/dev/null || hostname)
BRANCH=$(git branch --show-current)

secret_scan() { # scans staged changes; prints offending lines
    local diff; diff=$(git diff --cached -U0 | grep '^+' | grep -v '^+++')
    local pat='ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----'
    pat="$pat|SSHPASS='[^<\$' ]+'|[Pp]assword[\`'\" ]*[:=]?[ ]*\`[^\`<>]{3,}\`|rtsp://[^<:/ @]+:[^<@/ ]+@"
    pat="$pat|https://[^/:@ ]+:[^/@ ]{8,}@github\.com"
    local hits; hits=$(printf '%s\n' "$diff" | grep -En "$pat")
    # Optional machine-local denylist of literal secrets (one per line), never committed.
    local deny="$GG_STATE/secret-denylist.txt"
    if [ -f "$deny" ]; then
        while IFS= read -r s; do
            [ -n "$s" ] || continue
            printf '%s\n' "$diff" | grep -qF -- "$s" && hits="$hits
(denylisted literal found)"
        done < "$deny"
    fi
    [ -n "$hits" ] && { printf '%s\n' "$hits" | head -5; return 1; }
    return 0
}

# INDEX.md is generated from the notes: a rebase that conflicts only there is resolved by regenerating it.
kb_index() { python3 "$GG_KNOWLEDGE/tools/kb.py" index >/dev/null 2>&1; }
in_rebase() { [ -d "$(git rev-parse --git-path rebase-merge)" ] || [ -d "$(git rev-parse --git-path rebase-apply)" ]; }
resolve_index_only() {   # succeeds only if a rebase stopped on INDEX.md conflicts alone and could be finished
    in_rebase || return 1
    local i=0 c
    while in_rebase; do
        c=$(git diff --name-only --diff-filter=U)
        [ "$c" = "INDEX.md" ] || return 1
        kb_index; git add INDEX.md
        GIT_EDITOR=true git rebase --continue >/dev/null 2>&1 || true
        i=$((i+1)); [ "$i" -lt 50 ] || return 1
    done
    return 0
}

case "${1:-status}" in
  pull)
    G fetch -q origin 2>/dev/null || { echo "[gg-knowledge] offline — using local copy ($(git rev-parse --short HEAD))"; exit 3; }
    behind=$(git rev-list --count HEAD..origin/"$BRANCH" 2>/dev/null || echo 0)
    if [ "$behind" -gt 0 ]; then
        if ! G pull -q --rebase --autostash origin "$BRANCH" 2>/dev/null && ! resolve_index_only; then
            git rebase --abort 2>/dev/null
            echo "[gg-knowledge] PULL CONFLICT in $GG_KNOWLEDGE — resolve (git status) before editing knowledge"; exit 4
        fi
        echo "[gg-knowledge] pulled $behind new commit(s); now at $(git rev-parse --short HEAD)"
    else
        echo "[gg-knowledge] up to date at $(git rev-parse --short HEAD)"
    fi ;;
  push)
    kb_index
    # Commit ONLY the files this session wrote (recorded by plugin/hooks/track_paths.py), never `git add -A`: other
    # sessions' half-finished edits stay theirs. Fragments and curator edits commit themselves.
    PF="$HOME/.gg-state/sessions/${GG_SESSION_ID:-none}.paths"
    mine=""
    if [ -f "$PF" ]; then
        mine=$(sort -u "$PF" | while read -r f; do [ -n "$(git status --porcelain -- "$f" 2>/dev/null)" ] && printf '%s\n' "$f"; done)
    fi
    if [ -n "$mine" ]; then
        printf '%s\n' "$mine" | while read -r f; do git add -A -- "$f"; done
        : > "$PF"
        if ! out=$(secret_scan); then
            git reset -q
            echo "[gg-knowledge] NOT COMMITTED — possible secret in staged knowledge edits:"; echo "$out"
            echo "[gg-knowledge] remove it (credentials never go in git), then the next sync commits"; exit 4
        fi
        if ! cout=$(git commit -q -m "Update knowledge from $HOST (auto-sync)" 2>&1); then
            held=$(printf '%s\n' "$cout" | sed -n 's/^\[now-guard\]   \(now\/[^ ]*\) —.*/\1/p')
            if [ -n "$held" ]; then   # commit everything else; leave the offending now/ files uncommitted
                git reset -q -- $held
                git diff --cached --quiet || git commit -q -m "Update knowledge from $HOST (auto-sync)" || true
                guard_msg="$cout"
            fi
        fi
    fi
    if [ -n "$guard_msg" ]; then echo "$guard_msg"; echo "[gg-knowledge] those now/ files were NOT committed — fix them now"; fi
    ahead=$(git rev-list --count origin/"$BRANCH"..HEAD 2>/dev/null || echo 0)
    [ "$ahead" -gt 0 ] || push_exit 0
    if ! G pull -q --rebase --autostash origin "$BRANCH" >/dev/null 2>&1 && ! resolve_index_only; then
        if in_rebase; then
            git rebase --abort 2>/dev/null
            echo "[gg-knowledge] PUSH BLOCKED: rebase conflict with origin in $GG_KNOWLEDGE — resolve and push manually"; push_exit 4
        fi
        echo "[gg-knowledge] offline — $ahead commit(s) waiting to push"; push_exit 3
    fi
    G push -q origin "$BRANCH" 2>/dev/null || { echo "[gg-knowledge] push failed — $ahead commit(s) waiting"; push_exit 3; }
    echo "[gg-knowledge] pushed $ahead commit(s)"; push_exit 0 ;;
  status)
    dirty=$(git status --porcelain | wc -l | tr -d ' ')
    ahead=$(git rev-list --count origin/"$BRANCH"..HEAD 2>/dev/null || echo "?")
    echo "[gg-knowledge] $(git rev-parse --short HEAD) on $BRANCH, $dirty uncommitted file(s), $ahead unpushed commit(s)" ;;
  *) echo "usage: knowledge-sync.sh pull|push|status" >&2; exit 1 ;;
esac
}
__gg_main "$@"; exit $?
