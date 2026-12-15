---
summary: Current work streams — one short state file per active stream
type: index
status: current
updated: 2026-12-15
---
# now/ — what we are working on

One file per active work stream (`now/<stream>.md`), each <= 80 lines / 6000 characters: goal, decisions in force,
current state (dated, CONFIRMED / SUSPECTED), blocked on, next step. **State, not a log**: rewrite lines that are no
longer true, never append a dated entry (the pre-commit hook refuses files that grew or whose `updated:` is not today).
`now/DIGEST.md` is generated at every session start from the `summary:` of each file with `status: active`.

Start from [example-stream.md](example-stream.md) (dormant, so it is not loaded).

## Active
(none yet)

## Dormant
- [example-stream.md](example-stream.md) — the format of a now/ file
