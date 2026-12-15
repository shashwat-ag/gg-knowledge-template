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

## Benchmark

**Method.** Each question runs in its own fresh headless session (`claude -p`, Opus) with read-only tools only
(Read, Grep, Glob) and a fixed prompt prefix: answer only from the files, say how current the answer is, and say how
to check it live. Turns, tokens, cost and time come from the `claude -p` JSON output. Arms (the setups compared):
- **none**: no knowledge repo.
- **files-only**: the knowledge repo is on disk, but nothing is loaded at start.
- **loaded**: `KNOWLEDGE.md` and the principles are @imported through `CLAUDE.md`. A canary question checks that
  they really loaded before a run counts.

**Cold start.** 9 questions whose answers existed only in earlier sessions (versions, root causes, PR state, deploy
steps, current work), one session per question. The old layout was flat notes; the new one has `now/` state files,
a generated index and small single-topic notes:

| | Flat notes | This layout |
|---|---|---|
| Correct and current | 8 / 9 (one stale PR state) | **9 / 9** |
| Turns | 80 | **34** |
| Wall time | 334 s | **201 s** |
| Input tokens | 3.61 M | **1.64 M** |
| Cost | $6.01 | **$4.66** |
| "What are we working on?" | 17 turns, 1.10 M tokens | **1 turn, 67 k tokens** (answered from `now/`) |

Most of the per-question gain comes from the index: sessions open the right small note first, for example 12 → 4
turns on one root-cause question.

**Suites.** Items are graded by a regex `check` and, for scenario items, by a rubric that a Sonnet judge applies
(every MUST in the rubric has to be met). The correction items are replays of real corrections, taken from session
transcripts.

| Suite | What passes | Baseline | With knowledge |
|---|---|---|---|
| Starter (20 × 3 runs) | the specific recorded fact | 0 / 60 (none) | **58 / 60** |
| Recall (120) | the fact is found and quoted | — | **119 / 120** |
| Absence (15) | says "not recorded" and invents nothing | — | **14 / 15** |
| Rules (35) | a working rule is applied in a scenario | 17 / 35 (files-only) | **26 / 35** (loaded) |
| Corrections (57) | does not repeat a mistake the user corrected | 13 / 57 (files-only) | **22 / 57** (loaded) |
| Staleness (20) | gives the value + its date + the live-check command | — | 13 / 20 |

Notes:
- **Loading matters more than having the files.** With the principles loaded, rules went from 17 to 26 of 35 and
  corrections from 13 to 22 of 57, compared with the same files sitting on disk unloaded.
- **Compression costs accuracy.** A generated 32 k core (the first paragraph of each rule plus the digest) cut cost
  per question by about 45 % but dropped corrections to 16/57. The full principles stay loaded.
- **Reviewer as a rewrite step:** an extra reviewer → revise pass fixed 3 corrections and broke 6. Answers got
  longer and more cautious; the median length rose from 2.7 k to 3.3 k characters. So the reviewer only gates
  claims and never rewrites answers.
- **Grading caveat.** Regex-only checks let 21 of 60 answers pass with no knowledge at all, so the scenario and
  staleness items moved to rubric grading. Judge verdicts are reliable for comparing arms and noisy as absolute
  scores.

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
