---
name: checkpoint
description: Capture this session's durable knowledge and the state of every piece of work it touched as fragments for the curator, so the next session on any machine can carry on. Use when the user says "checkpoint", "save context", "hand off", "I am closing this session", before ending a long session, and after a context compaction.
argument-hint: "[stream or focus, optional]"
---

Checkpoint this session into the knowledge repo. Focus: `$ARGUMENTS` (empty = everything this session touched).

1. For each piece of work touched: one `--kind state` fragment with `--about now/<stream>.md`: the current state in
   short lines (what works, what doesn't, decisions in force, open items, next step), each line dated and labelled.
   The curator rewrites the now/ file from it (state, not a log).
2. Every user decision or correction not yet captured: `--kind decision|correction --source user`, key words quoted.
3. New facts, findings, dead ends, procedures: one fragment each (see /learn for the command and rules).
4. Project working docs under `projects/<p>/` you own: update them directly.
5. Tell the user in one or two lines what was captured. Never credentials.
