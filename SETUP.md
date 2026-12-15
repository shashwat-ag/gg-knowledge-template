# Setup

About 10 minutes per machine. You end up with **your own private** knowledge repo, cloned on every machine you work
from, wired into the folders where you start Claude Code.

Requirements: Claude Code (`claude` on PATH), git, Python 3, `gh` (optional, for `kb.py prs`), macOS or Linux.

---

## 1. Create your private copy (once)

Do **not** work in this public template: your notes will hold internal hostnames, decisions and project state.

```bash
# from this template, as a new PRIVATE repo under your account
gh repo create <you>/gg-knowledge --private --template shashwat-ag/gg-knowledge-template --clone
cd gg-knowledge
```
(Or on GitHub: **Use this template → Create a new repository → Private**.)

Keep the clone in a stable place. Every hook and setting points at its absolute path, e.g.
`~/work/gg-knowledge`.

## 2. Wire a workspace (per machine, per workspace)

A *workspace* is the folder you start `claude` in, usually the parent folder of your repo checkouts.

```bash
~/work/gg-knowledge/install/install.sh ~/work            # the folder you launch claude from
```

This:
- adds the hooks (session start, per-prompt pointers, stop sync) and `GG_KNOWLEDGE` / `GG_WORKSPACE` to
  `~/work/.claude/settings.local.json` (a backup is kept)
- links `/learn` and `/checkpoint` into `~/work/.claude/skills/`
- links `kb-capture`, `kb-search`, `kb-curate`, `kb-curate-run` into `~/.local/bin` (put it on your `PATH`)
- sets the repo's git hooks path (the `now/` guard)

Then do the two steps it prints:

```bash
# a) load the knowledge in every session started here (or in CLAUDE.local.md to keep it out of git)
echo '@/Users/<you>/work/gg-knowledge/KNOWLEDGE.md' >> ~/work/CLAUDE.md

# b) install the plugin: note guard, review gate, reader agents
claude plugin marketplace add ~/work/gg-knowledge
claude plugin install gg@gg
```

**Optional: sessions started in subfolders.** Claude Code inherits `CLAUDE.md` from parent folders but not
`.claude/settings`. If you sometimes start `claude` inside a repo checkout (`~/work/api`), add the user-level hooks.
They act only under the roots you give, and they also keep transcripts for about 10 years instead of 30 days, so
`kb.py recall` can search them:

```bash
~/work/gg-knowledge/install/install-user.sh --roots ~/work
```

## 3. First session: check that it loaded

Start `claude` in `~/work`. The first lines of the session should include:

```
[gg-knowledge] up to date at <sha>
[gg-knowledge] Loaded: KNOWLEDGE.md, principles/, now/DIGEST.md. ...
```

The first time, Claude Code may ask you to approve the external `@import` of `KNOWLEDGE.md`. Approve it. Then ask
Claude *"what are your working principles?"*. It should answer from `principles/`.

Check from a shell:
```bash
python3 ~/work/gg-knowledge/tools/kb.py check      # 0 errors
python3 ~/work/gg-knowledge/tools/kb.py budget     # what loads every session (limit 60 000 chars)
kb-search principles                                # finds the principle notes
```

## 4. Run the curator on one machine

Sessions only write fragments to `inbox/`. The curator merges them into notes. Run it on **one** of your machines
(the one that is on most often), by hand or on a schedule:

```bash
kb-curate-run                                       # merges up to 20 fragments, commits, pushes
```

Every 30 minutes with cron (`crontab -e`):
```
*/30 * * * * GG_KNOWLEDGE=$HOME/work/gg-knowledge $HOME/work/gg-knowledge/plugin/bin/kb-curate-run >/dev/null 2>&1
```
Each fragment is one headless `claude -p` call (default model `claude-opus-5-5`, about $0.40 per fragment in my
test; change it with `--model` in `kb-curate-run`). Log: `~/.gg-state/curator.log`. Every decision is appended to `inbox/curation-log.md`.

The background extractor (Stop hook, every 6 prompts or 2 MB of transcript, detached) uses
`claude-sonnet-5-5`. Tune it with `GG_EXTRACT_PROMPTS` / `GG_EXTRACT_MB`.

## 5. Add your other machines

On each machine (laptop, build server, dev box): clone **your** private repo, then repeat step 2. Every session
pulls at start and pushes at the end, so all your machines share one memory. Several sessions at once are fine:
fragments are new files, and each session commits only the files it wrote.

## 6. Make it yours (first week)

1. **Principles.** `principles/*.md` are starter rules. Edit them by hand in the first days. After that, every
   correction you give Claude becomes a `correction` fragment, and the curator adds it (principles change only from
   source `user`). Keep each rule short, with one line on where it came from.
2. **`reference/system-map.md`.** Your services, ports, data flow, and where logs live. Ask Claude to draft it from
   the code, then correct it.
3. **`reference/known-issues.md`.** Log lines that look alarming but are harmless. This stops a lot of misdiagnosis.
4. **`devices/<host>.md`.** One per server/environment, with `aliases: [hostname, ip]` so that naming it in a prompt
   points at the note. Write the user and auth method only, **never the password**.
5. **`now/<stream>.md`.** One per thing you are actively working on (copy `now/example-stream.md`, set
   `status: active`, list it under *Active* in `now/README.md`).
6. **Reader agents.** Copy `plugin/agents/code-reader.md` once per repo (`api-reader.md`, …) and fill in the path.
   Reinstall the plugin after adding agents: `claude plugin install gg@gg`.
7. **Contracts.** Interfaces shared between repos go in `contracts/<name>.md` with a `paths:` front-matter list.
   They are linked into `.claude/rules` and load only when matching files are touched.

## Day to day

You mostly do nothing. Hooks pull, index, capture and push.

| You want to… | Do |
|---|---|
| record something now | `/learn <what>`, or just tell Claude "remember that …" |
| hand off / end a long session | `/checkpoint` |
| find what you know | `kb-search <words>`, or ask Claude (it searches) |
| search old conversations on this machine | `python3 tools/kb.py recall <terms>` |
| skip the reviewer for a session | start with `GG_REVIEW=off claude` |
| see what loads every session | `python3 tools/kb.py budget` |
| flag notes that call merged PRs "open" | `export GG_PR_REPOS="org/api=\bapi\b;org/web=\bweb\b"`, then `python3 tools/kb.py prs --refresh` |

## Note format

Every note starts with front matter (`kb.py check` enforces it):

```markdown
---
summary: One line, <= 100 chars: what this note answers
type: facts|finding|runbook|decisions|plan|code-note|reference|state|index
status: current|active|dormant|historical|superseded|open|resolved
updated: 2026-12-15
aliases: [api-prod-1, 10.0.0.12, PR-742]      # names only; they trigger "→ note" pointers
---
# Title
```

Budgets: a note is at most 150–200 lines, a folder README 100, a `now/` file 80 lines / 6,000 characters / 400
characters per line. Facts carry a date and a label (CONFIRMED / SUSPECTED). Values that change by themselves carry
the command to check them live.

## Safety notes

- Keep your knowledge repo **private**.
- The stop sync refuses to commit anything that looks like a token, private key or password, and `kb-capture`
  refuses it too. Add literal secrets to `<workspace>/.claude/gg/secret-denylist.txt` (machine-local, one per line)
  to block them as well.
- Session transcripts stay on each machine (`~/.claude/projects`) and are never committed.

## Troubleshooting

| Symptom | Check |
|---|---|
| No `[gg-knowledge]` lines at session start | `.claude/settings.local.json` in the folder you launched from has the hooks? Started in a subfolder → step 2 optional |
| Principles not known | the `@…/KNOWLEDGE.md` line is in that folder's (or a parent's) `CLAUDE.md`; approve the external import |
| "shared note — only the curator edits it" | expected: capture a fragment (`kb-capture …`) instead |
| `[now-guard] REFUSED` | rewrite the `now/` file (shorter, today's `updated:`), don't append |
| Fragments pile up in `inbox/` | the curator isn't running: `kb-curate-run`, see `~/.gg-state/curator.log` |
| `kb-search: command not found` | `~/.local/bin` not on `PATH`, or use `python3 $GG_KNOWLEDGE/plugin/bin/kb_search.py` |
| Push/pull conflict message | `git -C $GG_KNOWLEDGE status`, resolve, `hooks/knowledge-sync.sh push` |
