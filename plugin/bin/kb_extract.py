#!/usr/bin/env python3
"""Background capture: read the new part of a session transcript, ask a cheap model for the durable
knowledge in it, write each item as an inbox fragment (kb_capture), push once. Replaces the per-prompt reminder.

  kb_extract.py --transcript PATH --session ID [--repo GG] [--model claude-sonnet-5-5] [--min-chars 4000]

Remembers the byte offset per session in $GG_STATE/extract/<session>.off, so each run reads only new text.
Run detached from the Stop hook (throttled there). Never blocks the user's session.
"""
import json, os, subprocess, sys

HERE = os.path.dirname(os.path.realpath(__file__))
STATE = os.path.join(os.environ.get("GG_STATE") or os.path.expanduser("~/.gg-state"), "extract")
SCHEMA = json.dumps({"type": "object", "properties": {"items": {"type": "array", "items": {"type": "object",
    "properties": {"kind": {"type": "string", "enum": ["fact", "decision", "correction", "finding", "procedure",
                                                      "state", "dead-end"]},
                   "source": {"type": "string"}, "label": {"type": "string", "enum": ["CONFIRMED", "SUSPECTED"]},
                   "title": {"type": "string"}, "about": {"type": "string"}, "body": {"type": "string"}},
    "required": ["kind", "source", "label", "title", "body"]}}}, "required": ["items"]})

PROMPT = """Below is the new part of a Claude Code work session (user + assistant text) on the user's software (services,
repos, environments). Extract ONLY durable knowledge a future session could not get from the code: user decisions and
corrections (quote the user's key words), verified environment / service facts, root causes with evidence, dead ends (what was tried
and ruled out, why), procedures that worked, changes in the state of a piece of work. NOT: conversation, plans not
carried out, things the code shows, facts that change by themselves (PR state, disk %, versions — give the lookup
command instead), credentials (never), anything already obviously routine.
Each item: kind; source = user | code:<repo>@<sha> | env:<host>:<command> | log | session | agent | web | colleague;
label CONFIRMED only if checked in the session (or the user's own words), else SUSPECTED; title (<= 80 chars); about =
service / repo / project names or note paths it belongs to; body = 1–5 distilled lines with dates and evidence pointers.
Return {"items": []} when nothing qualifies. Most sessions yield 0–5 items.

SESSION TEXT:
"""


def text_since(path, off):
    out = []
    with open(path, "rb") as f:
        f.seek(off)
        data = f.read()
    for line in data.decode("utf-8", "replace").splitlines():
        try:
            e = json.loads(line)
        except Exception:
            continue
        if e.get("isSidechain") or e.get("type") not in ("user", "assistant"):
            continue
        c = (e.get("message") or {}).get("content")
        if isinstance(c, str):
            t = c
        elif isinstance(c, list):
            t = "\n".join(x.get("text", "") for x in c if isinstance(x, dict) and x.get("type") == "text")
        else:
            t = ""
        t = t.strip()
        if not t or t.startswith(("<system-reminder>", "<task-notification>", "Stop hook feedback", "<command-")):
            continue
        out.append(("USER: " if e["type"] == "user" else "ASSISTANT: ") + t[:4000])
    return "\n\n".join(out), off + len(data)


def main(a):
    opt = {"model": "claude-sonnet-5-5", "min-chars": "4000",
           "repo": os.environ.get("GG_KNOWLEDGE") or os.path.dirname(os.path.dirname(HERE))}
    i = 0
    while i < len(a):
        opt[a[i][2:]] = a[i + 1]; i += 2
    os.makedirs(STATE, exist_ok=True)
    offf = os.path.join(STATE, opt["session"][:36] + ".off")
    off = int(open(offf).read()) if os.path.exists(offf) else 0
    txt, new_off = text_since(opt["transcript"], off)
    if len(txt) < int(opt["min-chars"]):
        return 0
    txt = txt[-150000:]
    p = subprocess.run(["claude", "-p", PROMPT + txt, "--output-format", "json", "--model", opt["model"],
                        "--json-schema", SCHEMA, "--tools", "", "--no-session-persistence"], cwd="/tmp",
                       capture_output=True, text=True, timeout=600)
    try:
        j = json.loads(p.stdout)
        items = (j.get("structured_output") or json.loads(j.get("result") or "{}")).get("items", [])
    except Exception:
        return 1
    n = 0
    for it in items[:10]:
        r = subprocess.run([sys.executable, os.path.join(HERE, "kb_capture.py"), "--repo", opt["repo"], "--kind",
                            it["kind"], "--source", it["source"] or "session", "--label", it["label"], "--title",
                            it["title"][:120], "--session", opt["session"], "--no-push"]
                           + (["--about", it["about"]] if it.get("about") else []),
                           input=it["body"], capture_output=True, text=True)
        n += r.returncode == 0
    open(offf, "w").write(str(new_off))
    if n:
        subprocess.run(["git", "-C", opt["repo"], "pull", "-q", "--rebase"], capture_output=True)
        subprocess.run(["git", "-C", opt["repo"], "push", "-q"], capture_output=True)
    print(f"extracted {n} fragment(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
