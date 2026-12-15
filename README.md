# gg-knowledge (template)

A personal, git-backed memory for Claude Code that is shared across all your sessions and machines. This repo holds
only the mechanism and no data. Each developer runs their own private copy. Setup: **[SETUP.md](SETUP.md)**.

## Architecture

```
SessionStart hook ── git pull → regenerate INDEX.md + now/DIGEST.md
CLAUDE.md @import ── KNOWLEDGE.md + principles/ + now/DIGEST.md   (always loaded, ~10 KB, 60 KB cap)
UserPromptSubmit  ── alias match on the prompt → "→ note" pointers (max 3)
session           ── kb-search (SQLite FTS5) / reader agents / kb-capture → inbox/<fragment>.md
Stop hook         ── secret scan → commit this session's files → push
                     every 6 prompts or 2 MB: detached extractor (claude -p, Sonnet) → inbox/ fragments
curator (1 host)  ── kb-curate-run: per fragment, claude -p (Opus) → ADD / EDIT / NOOP on notes → commit, push
```

## Mechanisms

- **Two layers.** A small always-loaded context (principles, one line per active work stream, a folder map),
  plus small single-topic notes with front matter that are read on demand.
- **Single writer.** A PreToolUse hook blocks sessions from editing shared notes. Sessions write new fragment
  files instead, so parallel sessions never conflict. The curator never deletes anything: old values are marked
  `[superseded <date>: new]`.
- **Background capture.** A detached extractor reads only the new part of each transcript (it keeps a byte
  offset per session).
- **`now/` is state, not a log.** A git pre-commit hook refuses a `now/` file over 80 lines, over 6,000
  characters, with a line over 400 characters, or without today's `updated:` date.
- **Secrets.** Regex scans run in both `kb-capture` and the sync, plus an optional machine-local literal
  denylist. Sync stages only the paths the session wrote (PostToolUse tracking), never `git add -A`.
- **Opposition review.** A Stop hook detects claim checkpoints (root cause, CONFIRMED, absence claims, prod
  changes, pushes) and asks for a fresh read-only reviewer agent to check them. Turn it off with `GG_REVIEW=off`.
- **Reader agents.** Read-only (enforced by a Bash allowlist hook). They return quotes with `path:line@sha`,
  never conclusions.
- **Lint.** `tools/kb.py check` checks front matter, size budgets, links, folder READMEs and the loaded-context
  budget.

## Benchmark (my repo; fresh `claude -p` sessions, same model)

Cold start, 9 questions answerable only from past sessions, comparing the old flat notes with this layout:

| | Before | After |
|---|---|---|
| Correct and current | 8 / 9 | **9 / 9** |
| Turns | 80 | **34** |
| Wall time | 334 s | **201 s** |
| Input tokens | 3.61 M | **1.64 M** |
| Cost | $6.01 | **$4.66** |
| "What are we working on?" | 17 turns, 1.10 M tokens | **1 turn, 67 k tokens** |

Suites (graded by regex plus a rubric judge):

| Suite | Baseline | With knowledge |
|---|---|---|
| Starter questions (20 × 3) | 0 / 60 (no knowledge) | **58 / 60** |
| Recall (120) | — | **119 / 120** |
| Absence: says "unknown", invents nothing (15) | — | **14 / 15** |
| Rule application (35) | 17 / 35 (notes on disk only) | **26 / 35** (principles loaded) |
| Replays of real user corrections (57) | 13 / 57 (notes on disk only) | **22 / 57** (principles loaded) |
| Changing facts: dated value + live check (20) | — | 13 / 20 |

Findings:
- A compressed 32 k startup context was about 45 % cheaper but scored 16/57 on correction replays, against 22/57
  with the full principles.
- Running the reviewer as an automatic rewrite step fixed 3 answers and broke 6, so here it only gates claims.

## Layout

| Path | Contents |
|---|---|
| `KNOWLEDGE.md` | entry point, @imported from the workspace `CLAUDE.md` |
| `principles/` | starter working rules (always loaded) |
| `now/` | one state file per active work stream; `DIGEST.md` is generated |
| `devices/ findings/ projects/ reference/ conventions/ contracts/ library/` | note folders (empty) |
| `inbox/` | fragments awaiting the curator |
| `plugin/` | `gg` plugin: `kb-capture`, `kb-search`, `kb-curate-run`, extractor, guards, review gate, agents |
| `hooks/` | session start, prompt pointers, stop sync, git pre-commit |
| `skills/` | `/learn`, `/checkpoint` |
| `tools/kb.py` | `index`, `check`, `budget`, `aliases`, `recall`, `catalog`, `prs` |
| `install/` | workspace and user-level installers |

Requirements: Claude Code, git, Python 3 (standard library only), macOS or Linux, and a private GitHub repo.
