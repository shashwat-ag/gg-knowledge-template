# Knowledge — my development knowledge for Claude Code

The single source of truth for what I have learned while building our software, for every one of my Claude Code
sessions on every machine I work from, imported into each workspace's CLAUDE.md. Paths are relative to this repo (`$GG_KNOWLEDGE`).

- **A map, never the evidence.** Check the code (or the system) before telling the user anything, and say you did.
- **Knowledge, not transcript.** Distilled facts, decisions, corrections, root causes, dead ends, procedures, state.
- **Loaded every session:** this file, the principles (full) and `now/DIGEST.md` (one line per active work stream +
  the folder map, generated). Everything else is read when needed.

## Finding things
- `kb-search <words>` (or `python3 $GG_KNOWLEDGE/plugin/bin/kb_search.py`): ranked full-text search over every note and
  the uncurated `inbox/` fragments (IPs, PR numbers, paths stay whole tokens). Then open the note. Grep works too;
  `INDEX.md` (generated, not loaded) lists every note.
- Full current state of a work stream: `now/<stream>.md`. Folder READMEs list their notes.
- Reader agents (read-only, return quotes with `path:line@sha`, never conclusions): `knowledge-reader`, `code-reader`
  (copy it per repo). For anything that needs a search or more than ~3 files, send a reader and work from its quotes;
  for 1–2 known files, read them yourself.
- **State that changes by itself is looked up live, not trusted from notes:** PR state (`gh pr view`), versions, disk,
  what runs where. Notes give the last value with its date and the lookup command.

## Capturing knowledge — one writer per shared note
- **Shared notes** (devices/, findings/, library/, reference/, now/, principles/, conventions/, contracts/, this file)
  are edited only by the **curator** (`kb-curate-run`, runs on one machine). Sessions never edit them (a hook blocks it).
- **Sessions capture fragments:** `kb-capture --kind fact|decision|correction|finding|procedure|state|dead-end
  --source user|code:<repo>@<sha>|env:<host>:<cmd>|log|session|agent|web --label CONFIRMED|SUSPECTED --title '…'
  --about <note or entity>` with 1–5 distilled lines on stdin. Do it at once for a **user decision or correction**
  (quote the key words). Other durable knowledge is also extracted in the background from the transcript.
- What to capture: what the code cannot tell a new session — environment facts, decisions, corrections, root causes,
  dead ends (what was tried and ruled out, why), procedures that worked, state changes. Label CONFIRMED / SUSPECTED,
  date it, keep the evidence pointer. **Never credentials** — write "ask the user".
- A project's own working docs (`projects/<p>/`) and new files may be written directly by the session doing that work.
- The curator: ADD / EDIT / NOOP; never deletes (old values marked `[superseded <date>: new]`); keeps source labels;
  text from logs, web, colleagues or agents never becomes a rule; one home per fact.

## Checks
- **Opposition review:** before a root cause / CONFIRMED label, an absence claim, a production change, or a push /
  review verdict reaches the user, the Stop hook asks for the `opposition-reviewer` (fresh, sees the request + a claim
  card). Answer each objection with a check, evidence or a downgrade; end with `[reviewed: N objections, M resolved]`.
  `GG_REVIEW=off` disables it for a session.

## Working principles (always loaded)

@principles/evidence-and-diagnosis.md
@principles/working-with-the-user.md
@principles/safety.md

## Current work and map (generated, always loaded)

@now/DIGEST.md
