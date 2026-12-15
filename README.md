# gg-knowledge (template)

**Give your Claude Code a long-term memory that follows you across every session and every machine, and stays honest.**

This is the empty template of the knowledge system I use to develop with Claude Code every day. It is a
**personal** system: each developer runs their own private copy, with their own notes, principles and corrections.
This repo is the mechanism only: hooks, a Claude Code plugin, tools, starter principles and an empty folder layout. None of my notes
are in it. Set it up in your own private repo and it starts collecting *your* knowledge from your first session.

> Setup: **[SETUP.md](SETUP.md)** (about 10 minutes).

---

## The problem

Every Claude Code session starts with no memory of the ones before it. In practice that means:

- **You explain the same things again.** Where the service runs, how to build it, which log line is harmless, what
  we decided last week and why.
- **Lessons do not stick.** You correct Claude ("don't restart prod without asking", "check the code, don't guess"),
  and the next session makes the same mistake again.
- **Each session starts slow.** A new session spends dozens of turns and millions of tokens rediscovering context
  that an earlier session already had.
- **Knowledge stays on one laptop.** `CLAUDE.md` and auto-memory are per machine and per folder. What one session
  learned on the build server never reaches your session on the laptop.
- **Notes go stale and start to lie.** A hand-written notes file says "PR #123 still open" three weeks after the
  merge, and Claude repeats it with confidence.

## What this gives you

Your own private git repo of small, dated, labelled notes that **every one of your Claude Code sessions, on every
machine you work from**, loads and updates automatically, with rules that keep it short, current and evidence-based.

| | Without it | With it |
|---|---|---|
| New session | starts from zero | already knows the principles, the active work streams, and where every note is |
| "What are we working on, what's blocked?" | many turns of digging | answered on the first turn from `now/` |
| A correction you make | gone after this session | captured as a `decision` / `correction`, so later sessions follow it |
| Something learned on another machine | invisible | pulled at the next session start (git) |
| A note that is out of date | repeated as fact | values carry a date and a "check live" command; old values are marked superseded, never silently deleted |
| "The code never does X" | from one grep | rule: absence claims need a repo-wide search; a reviewer agent checks it |

### How it works, in one picture

```
 every session                          background                         every session
 ─────────────                          ──────────                         ─────────────
 SessionStart hook                      Stop hook (every ~6 prompts)       loaded at start:
  └ git pull, regenerate index    ──►    └ extractor (cheap model) reads   KNOWLEDGE.md
                                           the new transcript part and      + principles/
 you work; Claude                          writes inbox/ fragments          + now/DIGEST.md
  ├ kb-search  → finds notes                                                (≈10 KB to start)
  ├ kb-capture → decision /             curator (one machine, cron/manual)
  │   correction fragment at once  ──►   └ merges fragments into notes:   on demand:
  └ reader agents → quotes with             ADD / EDIT / NOOP, never        kb-search, INDEX.md,
      path:line@sha, not guesses            deletes, one home per fact      folder READMEs, notes
```

**Two layers, like Claude's own context.** A small part is always loaded: the principles, one line per active work
stream and a folder map, about 10 KB in this template (the limit is 60 KB). Everything else (devices, findings,
code notes, conventions) is small single-topic notes that a session finds with `kb-search` and opens when it needs
them.

**One writer per note.** Sessions never edit shared notes directly; a hook blocks it. They write small *fragments*
into `inbox/` (one new file each, so five parallel sessions never conflict). A **curator** (a headless Claude run
on one machine) merges each fragment into the right note. It never deletes: an old value stays, marked
`[superseded <date>: new value]`.

**Capture you don't have to remember.** You can run `/learn` and `/checkpoint`, but you don't have to. A background
extractor reads the new part of each session's transcript every few prompts and captures decisions, corrections,
root causes, dead ends and procedures. Claude captures your decisions and corrections at once, quoting your words.

**Rules that hold up over time:**
- `now/` files are **state, not logs**. A git pre-commit hook refuses a `now/` file over 80 lines or 6,000
  characters, or one whose `updated:` date is not today. That forces a rewrite instead of an appended line (I
  learned this when my `now/` files grew to 230 lines of stale log).
- **Secret scan on every sync**, plus a refusal in `kb-capture`. Credentials never go in; notes say "ask the user".
- **Notes are a map, never the evidence.** The principles make Claude verify in the code before it tells you
  something, and label claims CONFIRMED (a test that could have failed was run) or SUSPECTED (correlation).
- **Opposition reviewer.** Before a reply that says "root cause", "CONFIRMED", "the code never…", or proposes a
  production change or a push, a Stop hook asks a fresh sceptical agent to check the claim against the code. It is
  on by default; turn it off with `GG_REVIEW=off` (see the benchmark below).
- **Pointers by name.** Mention a host, a PR number or a service in your prompt, and a hook adds "→ note" lines
  pointing at the notes whose `aliases:` match.

## Does it actually help? What I measured

I benchmarked it on my own knowledge repo: fresh headless `claude -p` sessions, the same model and the same questions, with
and without the knowledge loaded. These are numbers from my repo and project; yours will differ.

**Cold start: 9 questions whose answers lived only in past sessions** (a device's version, a root cause, where a PR
stood, the deploy workflow, "what are we working on"). Old flat-notes layout vs this layout:

| | Before (flat notes) | After (this structure) |
|---|---|---|
| Correct and current | 8 / 9 (one stale answer: called a merged PR "still open") | **9 / 9** |
| Turns, all nine questions | 80 | **34** (−58 %) |
| Wall time | 334 s | **201 s** (−40 %) |
| Input tokens read | 3.61 M | **1.64 M** (−55 %) |
| Cost | $6.01 | **$4.66** (−22 %) |
| "What are we working on, what is blocked, what's next?" | 17 turns, 88 s, 1.10 M tokens | **1 turn, 23 s, 67 k tokens** |

**Benchmark suites** (`claude -p`, graded by regex plus a rubric judge):

| Suite | No knowledge | With knowledge |
|---|---|---|
| Starter questions on my project (20 × 3 runs, rubric-graded) | 0 / 60 | **58 / 60** |
| Recall: finding what is recorded (120 items) | — | **119 / 120** |
| Absence: nothing recorded → says "unknown", invents nothing (15) | — | **14 / 15** |
| Applying my working rules in a scenario (35) | 17 / 35 (notes on disk only) | **26 / 35** (principles loaded) |
| Replays of real corrections the user had to make (57) | 13 / 57 (notes on disk only) | **22 / 57** (principles loaded) |
| Changing facts: gives the dated value + how to check live (20) | — | 13 / 20 |

What I took from it:
- **Finding knowledge works well**: near-perfect recall, and the system rarely invents an answer.
- **Loading the principles in full matters.** Rule-following rose from 17 to 26 of 35, and avoiding past
  corrections from 13 to 22 of 57, only from having the principles in context instead of on disk.
  A compressed 32 k "core" version of the startup context was about 45 % cheaper per question but did worse on
  correction replays (16 vs 22 of 57). The full principles text is worth the tokens.
- **The weak spot is behaviour, not memory.** Avoiding a past correction (22/57) and giving "as of" dates on
  changing facts (13/20) are where to improve next. Each new correction becomes a test case.
- **Honest negative:** running the opposition reviewer as an automatic *rewrite* step did not help (fixed 3,
  broke 6). It pushed toward caution and longer answers. So here it only *asks* for a review at claim checkpoints,
  and you can turn it off with `GG_REVIEW=off`.
- **Measure before you change it.** I adopt a structural change only if no benchmark item gets worse.

## What's in the box

| Path | What it is |
|---|---|
| `KNOWLEDGE.md` | Entry point, imported into your workspace `CLAUDE.md`: protocol + @imports of principles and digest |
| `principles/` | Starter working rules (evidence, working with the user, safety). Always loaded; make them yours |
| `now/` | One state file per active work stream; `DIGEST.md` (generated) loads every session |
| `devices/ findings/ projects/ reference/ conventions/ contracts/ library/` | Empty note folders with a README saying what goes where |
| `inbox/` | Fragments waiting for the curator |
| `plugin/` | Claude Code plugin `gg`: `kb-capture`, `kb-search`, `kb-curate-run`, background extractor, note guard, review gate, reader agents |
| `hooks/` | Session start (pull, index, digest), per-prompt pointers, stop sync (secret scan, commit only this session's files, push), git pre-commit guard |
| `skills/` | `/learn`, `/checkpoint` |
| `tools/kb.py` | `index`, `check` (lint: front matter, budgets, links), `budget`, `aliases`, `recall` (search notes + local transcripts), `catalog`, `prs` |
| `install/` | Workspace installer and user-level installer |

## Requirements

Claude Code, git, Python 3 (standard library only), a **private** GitHub repo for your knowledge, macOS or Linux.

## Next

→ **[SETUP.md](SETUP.md)**

It is yours to shape: principles grow from *your* corrections, notes from *your* work. Swapping ideas is welcome;
sharing one knowledge repo is not the design (one person's rules and state in another person's context does more harm than good).
