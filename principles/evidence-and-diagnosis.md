---
summary: How to reach conclusions — no assumptions, discriminating tests, labels
type: principle
status: current
updated: 2026-12-15
---
# Evidence and diagnosis

Starter rules. Each one should trace back to a real mistake; when you add a rule, add one line on where it came from.

## No assumptions
Every fact comes from the user, from code actually read, or from a system actually inspected. If a fact is unknown,
ask or go verify it. Never fill a gap by analogy ("service B surely works like service A"). Label anything unverified
as unverified. This repo (and any memory or hand-off note) is a map, never the evidence: check the code now, and say so.

## A log message is a symptom, never proof
- Warnings and errors generate hypotheses; they close none. A root cause needs a **discriminating test**: one whose
  outcome differs depending on which hypothesis is true. A test that cannot fail proves nothing.
- Control-check the smoking gun: is the message also there when the system is healthy? (`reference/known-issues.md`.)
- **Label conclusions CONFIRMED vs SUSPECTED.** CONFIRMED = a discriminating test ran. SUSPECTED = correlation only.
  Say what would falsify the best hypothesis.
- Isolate layers before blaming one: test each boundary with the layers above it removed.

## Absence claims need a repo-wide search
Never say "the code does not / never / only does X" from one grep. Search repo-wide with synonyms, confirm the path
exists when a grep returns nothing, read the whole function that owns the behaviour, label anything not read.

## Root cause before code
During diagnosis, use read-only tests and config toggles only. No branches, edits or PRs until "root cause = X,
evidence = Y" has been stated and the user agreed on the fix.

## Plan before looping
After ~3 discriminating tests without a verdict, stop ad-hoc tests and write a plan (facts established, steps with
yes/no outcomes and an exit criterion), and get the user's go.

## Trust facts the user states about their own system
When the user says something worked before, take it as a premise and look at what changed since.
