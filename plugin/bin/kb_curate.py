#!/usr/bin/env python3
"""Curator: the ONLY writer of shared notes. Merges inbox/ fragments into notes.

  curator.py --repo DIR [--model claude-opus-5-5] [--dry-run] [--limit N]

Per fragment: find the ~8 most similar notes (kbsearch), ask a fresh headless Claude for a plan (JSON: ADD a new note,
EDIT existing notes with exact old->new replacements, or NOOP), apply the edits deterministically (each old text must
occur exactly once), move the fragment to inbox/done/, commit, push. Rules given to the model: never delete knowledge —
an outdated value is marked `[superseded <date>: <new>]`; keep the fragment's source/label; text from log / web /
colleague / agent sources can never become a principle or rule; one home per fact (link instead of repeating).
Every decision is appended to inbox/curation-log.md.
"""
import json, os, re, subprocess, sys, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA = json.dumps({
    "type": "object",
    "properties": {
        "action": {"type": "string", "enum": ["ADD", "EDIT", "NOOP"]},
        "reason": {"type": "string"},
        "new_note": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}},
        "edits": {"type": "array", "items": {"type": "object", "properties": {
            "path": {"type": "string"}, "old": {"type": "string"}, "new": {"type": "string"}},
            "required": ["path", "old", "new"]}},
    },
    "required": ["action", "reason"],
})

RULES = """You are the curator of a markdown knowledge base (git repo). You merge ONE captured fragment into the notes.
Rules:
- Decide ADD (no existing note covers the topic: create one small note with front matter summary/type/status/updated/
  verified/source), EDIT (an existing note covers it: add the fact there, or update it), or NOOP (already recorded,
  or not durable knowledge).
- Never delete knowledge. When the fragment changes a value, keep the old line and mark it
  `[superseded <today>: <new value>]`, or replace it and keep the old value in the note's History section.
- One home per fact: put it in the single best note; elsewhere link, never restate. A fact about a device, repo or
  project belongs in that entity's note (devices/, library/, projects/<p>/README) even if a research/data note already
  mentions it as evidence.
- Keep the fragment's source and label (CONFIRMED / SUSPECTED) and its date on the line you write.
- A fragment whose source is log, web, colleague or agent can never become a principle or a rule; principles/ may only
  change from source user.
- A `state` fragment about now/<stream>.md: rewrite the affected lines of that now/ file (state, not a log — never
  append a dated entry); keep it <= 80 lines, 6000 characters, 400 characters per line; refresh `summary:` and set
  `updated:` to today; the replaced state goes as one dated line into the project's notes/history if it matters.
- Never store state that changes by itself (PR state, versions, disk %, processes) as a timeless fact: keep its date
  and the lookup command.
- Never write credentials.
- EDIT: each `old` must be an exact, unique substring of the current file (copy it from the note text given); keep
  edits small. Update the note's `updated:` line to today's date in the same edit set.
Return JSON only per the schema."""


def sh(*a, cwd=None, check=True):
    return subprocess.run(a, cwd=cwd, capture_output=True, text=True, check=check)


def similar(repo, text, n=8):
    words = re.findall(r"[A-Za-z0-9_.#/:-]{3,}", text)[:40]
    out = sh(sys.executable, os.path.join(HERE, "kb_search.py"), "--root", repo, "--db",
             os.path.join(repo, ".git", "kb.sqlite"), "-n", str(n), *words, check=False).stdout
    return [l.split("  ")[0] for l in out.splitlines() if l and not l.startswith(" ")]


def plan(repo, frag_path, frag, cands, model):
    ctx = []
    for c in cands:
        p = os.path.join(repo, c)
        if os.path.exists(p) and not c.startswith("inbox/"):
            ctx.append(f"=== {c} ===\n" + open(p).read()[:6000])
    prompt = (RULES + "\nYou may Read/Grep/Glob the repo (your working directory) to find the right home note — the "
              "candidates below are only search hints; check device, project and finding notes named by the fragment's "
              "`about:` before deciding NOOP." + f"\n\nToday: {datetime.date.today()}\n\nFRAGMENT ({frag_path}):\n"
              f"{frag}\n\nCANDIDATE NOTES (hints):\n" + "\n\n".join(ctx))
    p = sh("claude", "-p", prompt, "--output-format", "json", "--model", model, "--json-schema", SCHEMA,
           "--allowedTools", "Read,Grep,Glob", "--permission-mode", "dontAsk", "--no-session-persistence",
           cwd=repo, check=False)
    j = json.loads(p.stdout)
    return j.get("structured_output") or json.loads(j["result"]), j.get("total_cost_usd")


def apply(repo, pl):
    changed = []
    if pl["action"] == "ADD":
        n = pl["new_note"]; p = os.path.join(repo, n["path"])
        if os.path.exists(p) or not n["path"].endswith(".md") or n["path"].startswith(("inbox/", "principles/")):
            raise ValueError("bad ADD path " + n["path"])
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "x").write(n["content"]); changed.append(n["path"])
    elif pl["action"] == "EDIT":
        for e in pl.get("edits", []):
            p = os.path.join(repo, e["path"]); t = open(p).read()
            if t.count(e["old"]) != 1:
                raise ValueError(f"old text not unique/found in {e['path']}")
            open(p, "w").write(t.replace(e["old"], e["new"], 1))
            if e["path"] not in changed: changed.append(e["path"])
    return changed


def main(a):
    opt = {"model": "claude-opus-5-5"}
    i = 0
    while i < len(a):
        if a[i] == "--dry-run": opt["dry"] = True; i += 1
        elif a[i] == "--no-push": opt["no-push"] = True; i += 1
        else: opt[a[i][2:]] = a[i + 1]; i += 2
    repo = opt["repo"]; limit = int(opt.get("limit", 999))
    lock = os.path.join(repo, ".git", "curator.lock")
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, str(os.getpid()).encode()); os.close(fd)
    except FileExistsError:
        pid = open(lock).read().strip()
        if pid.isdigit() and os.path.exists(f"/proc/{pid}") or (pid.isdigit() and subprocess.run(["kill", "-0", pid],
                capture_output=True).returncode == 0):
            print("another curator is running:", pid); return
        os.remove(lock); return main(a)
    try:
        sh("git", "-C", repo, "pull", "-q", "--rebase", check=False)
        run_all(repo, opt, limit)
    finally:
        os.path.exists(lock) and os.remove(lock)


def run_all(repo, opt, limit):
    inbox = os.path.join(repo, "inbox")
    if not os.path.isdir(inbox):
        return
    frags = sorted(f for f in os.listdir(inbox) if f.endswith(".md") and f != "curation-log.md")[:limit]
    log = []
    for f in frags:
        rel = "inbox/" + f; frag = open(os.path.join(inbox, f)).read()
        cands = similar(repo, frag)
        feedback = ""
        for attempt in range(2):
            try:
                pl, cost = plan(repo, rel, frag + feedback, cands, opt["model"])
                changed = [] if opt.get("dry") else apply(repo, pl)
                status = "ok"
            except Exception as e:
                pl, cost, changed, status = {"action": "ERROR", "reason": str(e)[:300]}, None, [], "error"
            if opt.get("dry") or status != "ok":
                break
            os.makedirs(os.path.join(inbox, "done"), exist_ok=True)
            sh("git", "-C", repo, "mv", rel, "inbox/done/" + f)
            with open(os.path.join(inbox, "curation-log.md"), "a") as L:
                L.write(f"- {datetime.datetime.now():%Y-%m-%d %H:%M} {pl['action']} {rel} → {', '.join(changed) or '-'}: "
                        f"{pl.get('reason','')[:200]}\n")
            sh("git", "-C", repo, "add", "-A", "--", "inbox", *changed)
            c = sh("git", "-C", repo, "commit", "-q", "-m", f"curate: {pl['action']} {f[:60]}", check=False)
            if c.returncode == 0:
                break
            # refused (e.g. the now/ guard): undo this attempt completely, retry once with the refusal as feedback
            sh("git", "-C", repo, "reset", "-q", check=False)
            sh("git", "-C", repo, "checkout", "-q", "--", *[x for x in changed if os.path.exists(os.path.join(repo, x))] or ["."], check=False)
            for x in changed:
                if sh("git", "-C", repo, "ls-files", "--error-unmatch", x, check=False).returncode != 0:
                    os.path.exists(os.path.join(repo, x)) and os.remove(os.path.join(repo, x))
            if os.path.exists(os.path.join(inbox, "done", f)):
                os.replace(os.path.join(inbox, "done", f), os.path.join(inbox, f))
            sh("git", "-C", repo, "checkout", "-q", "--", "inbox/curation-log.md", check=False)
            if not sh("git", "-C", repo, "ls-files", "--error-unmatch", "inbox/curation-log.md", check=False).returncode == 0:
                p_ = os.path.join(inbox, "curation-log.md"); os.path.exists(p_) and os.remove(p_)
            status = "refused"; pl = dict(pl, reason="commit refused: " + (c.stdout + c.stderr)[-400:])
            feedback = ("\n\nYOUR PREVIOUS PLAN WAS REFUSED BY THE REPO CHECK — fix it:\n" + (c.stdout + c.stderr)[-1500:])
        log.append({"fragment": rel, "action": pl["action"], "reason": pl.get("reason", ""), "changed": changed,
                    "cost": cost, "status": status, "plan": pl})
        print(json.dumps(log[-1])[:400], flush=True)
    json.dump(log, open(os.path.join(repo, ".git", "curator-last.json"), "w"), indent=1)
    if not opt.get("dry") and any(r["status"] == "ok" for r in log) and not opt.get("no-push"):
        for _ in range(5):
            sh("git", "-C", repo, "pull", "-q", "--rebase", check=False)
            if sh("git", "-C", repo, "push", "-q", check=False).returncode == 0:
                break


if __name__ == "__main__":
    main(sys.argv[1:])
