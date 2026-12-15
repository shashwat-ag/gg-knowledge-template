#!/usr/bin/env python3
"""PreToolUse guard for reader agents: allow only read-only Bash; block everything else with exit 2.

Reads the hook JSON on stdin; only acts on tool_name == "Bash". A command is allowed when EVERY segment (split on
; && || | and newlines) starts with an allowed read-only program and contains no write redirection or mutating flag.
"""
import json, re, shlex, sys

ALLOWED = {"cat", "head", "tail", "sed", "grep", "rg", "ls", "wc", "find", "stat", "file", "awk", "sort", "uniq", "cut",
           "nl", "diff", "jq", "date", "echo", "pwd", "basename", "dirname", "realpath", "readlink", "test", "true",
           "kb-search"}
GIT_RO = {"log", "show", "grep", "diff", "blame", "ls-files", "rev-parse", "status", "branch", "tag", "cat-file"}
PY_RO = re.compile(r"(^|/)(kb|kbsearch)\.py$|(^|/)tools/kb\.py$")
BAD = re.compile(r"(^|[^<>&0-9])>{1,2}(?!&)|\btee\b|\bsed\b[^|]*\s-i\b|\bfind\b[^|]*\s-(delete|exec|execdir|ok)\b|"
                 r"\bawk\b[^|]*\bsystem\(|\bxargs\b")


def segment_ok(seg):
    seg = seg.strip()
    if not seg:
        return True
    try:
        w = shlex.split(seg)
    except ValueError:
        return False
    while w and re.match(r"^[A-Z_][A-Z0-9_]*=", w[0]):  # env assignments
        w = w[1:]
    if not w:
        return False
    prog = w[0].split("/")[-1]
    if prog in ALLOWED:
        return True
    if prog == "git":
        sub = next((x for x in w[1:] if not x.startswith("-") and x not in ("-C",)), "")
        if "-C" in w:
            i = w.index("-C"); rest = w[:i] + w[i + 2:]
            sub = next((x for x in rest[1:] if not x.startswith("-")), "")
        return sub in GIT_RO
    if prog in ("python3", "python") and len(w) > 1 and PY_RO.search(w[1]):
        return not any(x in ("index", "check", "commit") for x in w[2:3])
    return False


def allowed(cmd):
    if BAD.search(cmd) or "$(" in cmd or "`" in cmd:
        return False
    return all(segment_ok(s) for s in re.split(r"\|\||&&|[;|\n]", cmd))


def main():
    d = json.load(sys.stdin)
    if d.get("tool_name") != "Bash":
        return 0
    cmd = (d.get("tool_input") or {}).get("command", "")
    if allowed(cmd):
        return 0
    print("read-only agent: command blocked (only read-only programs, git log/show/grep/diff, kb search)",
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
