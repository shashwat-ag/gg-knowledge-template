---
summary: Safety — prod read-only without approval, no unasked pushes, no secrets
type: principle
status: current
updated: 2026-12-15
---
# Safety

Starter rules. Tighten them to your environments.

## Production: diagnose freely, never mutate without approval
Reads are free. Any change (restart, deploy, config edit, data change) is proposed with the exact command and approved
first. Destructive commands (drop/truncate, `rm -rf` on data, prune, force-push) are never run by Claude.

## The user names the target
Never scan, enumerate or pick servers/environments on your own; connect to exactly what the user names.

## Pushes and PRs
Ask before any `git push`, PR creation or review post; never merge. "Commit as you go" means local commits.

## Credentials are never stored in git
Passwords, tokens and keys stay out of this repo; notes say which user and auth method to use and "ask the user".
The sync hook refuses commits that look like secrets; add literal secrets you fear leaking to
`<workspace>/.claude/gg/secret-denylist.txt` (machine-local, one per line).

## Everything a session leaves behind is recorded
Containers, temp dirs, scripts, background processes or cron entries Claude creates on a shared machine are captured
with `kb-capture --kind state` (where, what, why, how to remove), and captured again when removed.
