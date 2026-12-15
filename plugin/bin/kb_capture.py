#!/usr/bin/env python3
"""`kb capture`: write one knowledge fragment as a NEW file in inbox/ and commit + push ONLY that path.

  capture.py --repo DIR --kind fact|decision|correction|finding|procedure|state --source SRC --title T [--about A,B]
             [--label CONFIRMED|SUSPECTED] [--session ID] [--no-push] < body_text

Never touches any other file, so 5–6 parallel sessions cannot conflict. Push retries rebase on conflicts of other
paths (impossible on this path by construction: the name carries host + session + time + slug).
"""
import datetime, os, random, re, socket, subprocess, sys, time

KINDS = {"fact", "decision", "correction", "finding", "procedure", "state", "dead-end"}
SOURCES = {"user", "code", "env", "device", "log", "colleague", "web", "agent", "session"}
SECRET = re.compile(r"(password|passwd|token|secret|api[_-]?key)\s*[:=]\s*\S+|ghp_[A-Za-z0-9]{20,}|"
                    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|://[^/\s:@]+:[^/\s@]+@", re.I)


def git(repo, *a, check=True):
    return subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True, check=check)


def main(a):
    opt = {}
    i = 0
    while i < len(a):
        if a[i].startswith("--"):
            k = a[i][2:]
            if k == "no-push":
                opt[k] = True; i += 1
            else:
                opt[k] = a[i + 1]; i += 2
        else:
            i += 1
    repo, kind, src, title = opt["repo"], opt["kind"], opt["source"], opt["title"]
    if kind not in KINDS: sys.exit(f"kind must be one of {sorted(KINDS)}")
    if src.split(":")[0] not in SOURCES: sys.exit(f"source must start with one of {sorted(SOURCES)}")
    body = sys.stdin.read().strip()
    if not body: sys.exit("empty body")
    if SECRET.search(body) or SECRET.search(title): sys.exit("refused: looks like a credential — write 'ask the user'")
    now = datetime.datetime.now()
    host = socket.gethostname().split(".")[0].lower()
    sess = (opt.get("session") or os.environ.get("CLAUDE_SESSION_ID") or "manual")[:8]
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:48]
    rel = f"inbox/{now:%Y-%m-%d_%H%M%S}-{host}-{sess}-{slug}.md"
    path = os.path.join(repo, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path): sys.exit("exists: " + rel)
    fm = [f"kind: {kind}", f"source: {src}", f"label: {opt.get('label', 'CONFIRMED' if src == 'user' else 'SUSPECTED')}",
          f"captured: {now:%Y-%m-%d %H:%M}", f"host: {host}", f"session: {sess}"]
    if opt.get("about"): fm.append(f"about: [{opt['about']}]")
    with open(path, "x") as f:
        f.write("---\n" + "\n".join(fm) + "\n---\n# " + title + "\n\n" + body + "\n")
    git(repo, "add", "--", rel)
    git(repo, "commit", "-q", "-m", f"capture: {title[:60]}", "--", rel)
    if opt.get("no-push"):
        print(rel); return
    for attempt in range(12):
        git(repo, "pull", "-q", "--rebase", check=False)
        r = git(repo, "push", "-q", check=False)
        if r.returncode == 0:
            print(rel); return
        time.sleep(random.uniform(0.2, 1.0) * min(2 ** attempt, 8))
    # still committed locally: the next capture or the Stop-hook sync pushes it
    print(rel + "  (committed; push deferred)")


if __name__ == "__main__":
    main(sys.argv[1:])
