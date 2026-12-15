---
name: learn
description: Record knowledge into the knowledge repo as a fragment for the curator — a verified fact, a user decision or correction, a code/environment gotcha, a finding, a dead end, a procedure that worked, or a change in the state of our work. Use whenever the user says "remember", "note this", "add to knowledge", or when a turn produced something a future session must know.
argument-hint: "[what to record]"
---

Record into the knowledge repo: `$ARGUMENTS` (empty = review this session for anything durable not yet captured).

Sessions do not edit shared notes; the curator (`kb-curate-run`, on one machine) merges fragments into them.

1. Decide what is durable: what the code cannot tell a new session — environment facts, user decisions and corrections (the
   user's key words quoted), root causes with evidence, dead ends (tried, ruled out, why), procedures that worked, state
   changes of a piece of work. Not conversation, not what the code shows, not state that changes by itself (give the
   lookup command instead), never credentials ("ask the user").
2. One fragment per fact:
   `kb-capture --kind <fact|decision|correction|finding|procedure|state|dead-end> --source <user|code:<repo>@<sha>|env:<host>:<cmd>|log|session|agent|web> --label <CONFIRMED|SUSPECTED> --title '<= 80 chars' --about <note path or service/repo/project>`
   with 1–5 distilled lines on stdin (dates, evidence pointer). Without the plugin on PATH:
   `python3 $GG_KNOWLEDGE/plugin/bin/kb_capture.py --repo $GG_KNOWLEDGE …`.
3. It commits and pushes only that new file. Tell the user in one line what was captured.
A project's own docs under `projects/<p>/` may be edited directly by the session working on that project.
