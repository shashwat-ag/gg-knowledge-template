#!/bin/bash
# Shared helpers for the knowledge tools. Source it; don't run it.
#
# GG_KNOWLEDGE  the knowledge repo clone (default: this file's repo)
# GG_WORKSPACE  the workspace the session runs in (default: $CLAUDE_PROJECT_DIR, else $PWD)
# GG_STATE      machine-local state: session counters, extractor offsets, optional secret denylist
#               (default: $GG_WORKSPACE/.claude/gg). Never committed.

GG_KNOWLEDGE="${GG_KNOWLEDGE:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
GG_WORKSPACE="${GG_WORKSPACE:-${CLAUDE_PROJECT_DIR:-$PWD}}"
GG_STATE="${GG_STATE:-$GG_WORKSPACE/.claude/gg}"
