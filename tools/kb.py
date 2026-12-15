#!/usr/bin/env python3
"""Knowledge-repo helper (stdlib only; Linux + macOS).

  kb.py index            regenerate INDEX.md (the compact, always-loaded index) from the notes' front matter
  kb.py check [--brief]  lint: front matter, size budgets, links, folder READMEs, now/ imports, INDEX freshness
  kb.py budget           size of everything KNOWLEDGE.md loads into every session, against the limits
  kb.py prs [--refresh]  live notes that call a PR open / draft although GitHub says merged or closed (needs `gh`)
  kb.py aliases [TEXT]   pointer lines for notes whose aliases occur in TEXT (stdin JSON {"prompt": ...} if no TEXT)
  kb.py recall TERM...   search the notes and this machine's Claude transcripts (all terms must match)
  kb.py catalog [DIR]    print path + summary of every note (optionally under DIR)

Notes are the .md files under the content folders; each starts with front matter:
  ---
  summary: <one line>
  type: state|facts|finding|runbook|decisions|plan|code-note|reference|index
  status: current|historical|superseded|active|dormant|open|resolved
  updated: YYYY-MM-DD
  aliases: [a, b]          (optional)
  ---
"""
import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT_DIRS = ["now", "principles", "conventions", "contracts", "devices", "findings", "projects", "reference", "library"]
SKIP_PARTS = ("/_migration/", "/tools/", "/patches/")
TYPES = {"state", "facts", "finding", "runbook", "decisions", "plan", "code-note", "reference", "index", "principle", "history",
         "device", "note"}
STATUSES = {"current", "historical", "superseded", "active", "dormant", "open", "resolved"}
NOTE_MAX, NOTE_TARGET, README_MAX, NOW_MAX = 200, 150, 100, 80
SUMMARY_MAX = 100          # a note's `summary:` — what the note answers; detail belongs in the body
INDEX_SUMMARY = 80         # INDEX.md shows at most this much of a summary
NOW_CHARS, NOW_LINE = 6000, 400   # a now/ file and one line of it, in characters (hooks/git/pre-commit refuses more)
LOADED_MAX = 60000         # KNOWLEDGE.md + imports (principles + generated now/DIGEST.md)
INDEX_SKIP_STATUS = ("historical", "superseded", "dormant")
# Ordinary words never fire a pointer: a wrong pointer costs more than none. Aliases are NAMES — services, hosts,
# PR numbers, tools, branches, config keys.
GENERIC_ALIASES = {"accept", "approaching", "approximate", "blockers", "checkpoint", "compaction", "corpus", "decide",
                   "deferred", "departing", "direction", "findings", "front", "rear", "reports", "runs", "rollback",
                   "walkthrough", "give up", "open items", "root causes", "smoke test", "stress test", "device list",
                   "fleet list", "auto mode", "code notes", "guard off", "jump start", "headway"}
POINTER_MAX = 3            # pointer lines per prompt
INDEX = "INDEX.md"


def rel(p):
    return os.path.relpath(p, ROOT).replace(os.sep, "/")


def notes():
    out = []
    for d in CONTENT_DIRS:
        base = os.path.join(ROOT, d)
        for dp, dns, fns in os.walk(base):
            dns[:] = sorted(x for x in dns if not x.startswith("."))
            for fn in sorted(fns):
                if not fn.endswith(".md") or fn in ("map.md", "DIGEST.md"):
                    continue
                p = os.path.join(dp, fn)
                r = "/" + rel(p)
                if any(s in r for s in SKIP_PARTS):
                    continue
                out.append(p)
    return out


def front(path):
    """Return (meta dict, body lines, n_lines). meta is {} when there is no front matter."""
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except (OSError, UnicodeDecodeError):
        return {}, [], 0
    meta = {}
    if lines and lines[0].strip() == "---":
        for i in range(1, min(len(lines), 60)):
            ln = lines[i]
            if ln.strip() == "---":
                return meta, lines[i + 1:], len(lines)
            m = re.match(r"^([A-Za-z_-]+):\s*(.*)$", ln)
            if m:
                k, v = m.group(1).lower(), m.group(2).strip()
                if v.startswith("[") and v.endswith("]"):
                    v = [x.strip().strip("'\"") for x in v[1:-1].split(",") if x.strip()]
                elif len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
                    v = v[1:-1]
                meta[k] = v
        return {}, lines, len(lines)  # unterminated front matter
    return {}, lines, len(lines)


def title(body):
    for ln in body:
        if ln.startswith("# "):
            return ln[2:].strip()
    return ""


# ---------------------------------------------------------------- index
def short_summary(s):
    """First clause of a summary, at most INDEX_SUMMARY characters."""
    s = re.sub(r"^\[[^\]]*\]\s*", "", s.strip())
    head = s.split(" — ")[0]
    if len(head) >= 30:
        s = head
    if len(s) > INDEX_SUMMARY:
        s = s[:INDEX_SUMMARY].rsplit(" ", 1)[0] + "…"
    return s


def build_index():
    """The always-loaded index: enough to know a note exists and open it. Left out: now/ and principles/ (loaded in
    full anyway), notes that are historical / superseded / dormant or verbatim history (counted per folder), and every
    note under a folder whose README is `status: dormant` (one line for the folder)."""
    metas = {}
    for p in notes():
        meta, body, _ = front(p)
        summ = meta.get("summary") or title(body) or "(no summary)"
        if isinstance(summ, list):
            summ = ", ".join(summ)
        metas[rel(p)] = (meta, summ)
    dormant = sorted(os.path.dirname(r) for r, (m, _) in metas.items()
                     if os.path.basename(r) == "README.md" and m.get("status") == "dormant")
    groups, hidden, folded = {}, {}, {}
    for r, (meta, summ) in metas.items():
        d = os.path.dirname(r)
        if d.split("/")[0] in ("now", "principles"):
            continue
        dd = next((x for x in dormant if d == x or d.startswith(x + "/")), None)
        if dd:
            folded[dd] = folded.get(dd, 0) + 1
            continue
        if meta.get("status") in INDEX_SKIP_STATUS or meta.get("type") == "history":
            hidden[d] = hidden.get(d, 0) + 1
            continue
        key = (0 if os.path.basename(r) == "README.md" else 1, r)
        groups.setdefault(d, []).append((key, "- %s — %s" % (os.path.basename(r), short_summary(summ))))
    out = ["<!-- GENERATED by tools/kb.py index from the notes' front matter — do not edit; run the tool. -->",
           "# INDEX — the notes, one short line each",
           "",
           "Per folder: file — what it answers (cut short). Full summaries, dates and the notes left out here (historical,",
           "superseded, dormant): `python3 tools/kb.py catalog [folder]`; search: `kb.py recall <terms>`. now/ and principles/",
           "are loaded in full and not listed. Open the note before relying on it; verify in code / on the device.",
           ""]
    for d in sorted(set(groups) | set(hidden)):
        out.append("## %s/" % d)
        out.extend(line for _, line in sorted(groups.get(d, [])))
        if d in hidden:
            out.append("- (+%d historical / superseded — `kb.py catalog %s`)" % (hidden[d], d))
        out.append("")
    if folded:
        out.append("## Dormant folders")
        for dd in dormant:
            out.append("- %s/ — %s (%d notes — `kb.py catalog %s`)" % (dd, short_summary(metas[dd + "/README.md"][1]), folded[dd], dd))
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def loaded_files():
    """KNOWLEDGE.md and every file it @imports: [(relative path, characters)]."""
    kn = os.path.join(ROOT, "KNOWLEDGE.md")
    ktext = open(kn, encoding="utf-8").read() if os.path.exists(kn) else ""
    out = [("KNOWLEDGE.md", len(ktext))]
    for imp in re.findall(r"^@(\S+)\s*$", ktext, re.M):
        fp = os.path.join(ROOT, imp)
        if os.path.exists(fp):
            out.append((imp, len(open(fp, encoding="utf-8").read())))
    return out


def now_size_problem(text):
    """Why a now/ file is too big to be loaded every session ('' when fine)."""
    why = []
    if len(text) > NOW_CHARS:
        why.append("%d chars (max %d)" % (len(text), NOW_CHARS))
    longest = max((len(l) for l in text.splitlines()), default=0)
    if longest > NOW_LINE:
        why.append("a line of %d chars (max %d)" % (longest, NOW_LINE))
    return "; ".join(why)


def cmd_budget(args):
    """Print what is loaded every session. --now-stdin: check one now/ file given on stdin (used by the commit hook)."""
    if "--now-stdin" in args:
        why = now_size_problem(sys.stdin.read())
        if why:
            print(why)
        return 1 if why else 0
    files = loaded_files()
    total = sum(n for _, n in files)
    if "--total" not in args:
        for r, n in sorted(files, key=lambda x: -x[1]):
            print("%7d  %s" % (n, r))
    print("%7d  loaded every session (limit %d)%s" % (total, LOADED_MAX, "  OVER" if total > LOADED_MAX else ""))
    return 1 if total > LOADED_MAX else 0


def cmd_index(args):
    text = build_index()
    path = os.path.join(ROOT, INDEX)
    old = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
    if old != text:
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        print("INDEX.md regenerated (%d notes)" % sum(1 for l in text.splitlines() if l.startswith("- ")))
    return 0


# ---------------------------------------------------------------- check
LINK = re.compile(r"\]\(([^)\s#]+)(?:#[^)]*)?\)")


def cmd_check(args):
    brief = "--brief" in args
    errs, warns, long_summ = [], [], []
    all_notes = notes()
    paths = set(rel(p) for p in all_notes)
    for p in all_notes:
        r = rel(p)
        meta, body, n = front(p)
        is_readme = os.path.basename(r) == "README.md"
        if not meta:
            errs.append("%s: no front matter" % r)
        else:
            s = meta.get("summary", "")
            if not s:
                errs.append("%s: no summary" % r)
            elif len(s) > SUMMARY_MAX:
                long_summ.append(r)
            if meta.get("type") and meta["type"] not in TYPES:
                warns.append("%s: unknown type '%s'" % (r, meta["type"]))
            if meta.get("status") and meta["status"] not in STATUSES:
                warns.append("%s: unknown status '%s'" % (r, meta["status"]))
            al = meta.get("aliases") or []
            for a in (al if isinstance(al, list) else [al]):
                if str(a).lower() in GENERIC_ALIASES:
                    warns.append("%s: alias '%s' is an ordinary word and never fires — use names only" % (r, a))
            if meta.get("updated") and not re.match(r"^\d{4}-\d{2}-\d{2}$", str(meta["updated"])):
                warns.append("%s: updated '%s' is not YYYY-MM-DD" % (r, meta["updated"]))
        if r.startswith("now/") and meta.get("status") != "dormant":
            why = now_size_problem(open(p, encoding="utf-8").read())
            if why:
                errs.append("%s: %s (budget) — keep state + a link here, move detail to its note" % (r, why))
        limit = NOW_MAX if r.startswith("now/") else (README_MAX if is_readme else NOTE_MAX)
        if meta and meta.get("type") == "history":
            pass  # verbatim archives (e.g. a retired now/ file) are not loaded and have no budget
        elif n > limit:
            (errs if n > limit * 1.5 else warns).append("%s: %d lines (budget %d) — split by topic" % (r, n, limit))
        elif not r.startswith("now/") and not is_readme and n > NOTE_TARGET and not r.startswith("principles/"):
            warns.append("%s: %d lines (target %d)" % (r, n, NOTE_TARGET))
        if brief:
            continue
        text = "\n".join(body)
        for m in LINK.finditer(text):
            tgt = m.group(1)
            if re.match(r"^[a-z]+:", tgt) or tgt.startswith("/"):
                continue
            full = os.path.normpath(os.path.join(os.path.dirname(p), tgt))
            if not os.path.exists(full):
                errs.append("%s: broken link -> %s" % (r, tgt))
    if not brief:
        # every note listed in its folder README (when the folder has one)
        for r in sorted(paths):
            d = os.path.dirname(r)
            if os.path.basename(r) == "README.md":
                continue
            readme = d + "/README.md"
            if readme in paths:
                rd = open(os.path.join(ROOT, readme), encoding="utf-8").read()
                if os.path.basename(r) not in rd and r not in rd:
                    warns.append("%s: not listed in %s" % (r, readme))
        # now/ files imported by KNOWLEDGE.md, and imports exist
        kn = os.path.join(ROOT, "KNOWLEDGE.md")
        ktext = open(kn, encoding="utf-8").read() if os.path.exists(kn) else ""
        imports = re.findall(r"^@(\S+)\s*$", ktext, re.M)
        for imp in imports:
            if not os.path.exists(os.path.join(ROOT, imp)):
                errs.append("KNOWLEDGE.md: import @%s does not exist" % imp)
        for r in ([] if "now/DIGEST.md" in imports else sorted(paths)):   # the digest stands in for now/ imports
            if r.startswith("now/") and r not in imports:
                meta, _, _ = front(os.path.join(ROOT, r))
                if meta.get("status", "active") == "active" or r == "now/README.md":
                    warns.append("%s: active now/ file not imported in KNOWLEDGE.md" % r)
        idx = os.path.join(ROOT, INDEX)
        if not os.path.exists(idx) or open(idx, encoding="utf-8").read() != build_index():
            warns.append("INDEX.md is stale — run tools/kb.py index")
    if long_summ:   # older notes; INDEX.md cuts them short — shorten when the note is next edited
        if "--summaries" in args:
            warns.extend("%s: summary over %d chars" % (r, SUMMARY_MAX) for r in long_summ)
        else:
            warns.append("%d notes have a summary over %d chars — shorten when next edited (list: check --summaries)" % (len(long_summ), SUMMARY_MAX))
    stale = pr_stale_lines() if not brief else None
    if stale:
        warns.append("%d line(s) call a merged / closed PR open — `kb.py prs` lists them" % len(stale))
    total = sum(n for _, n in loaded_files())
    if total > LOADED_MAX:
        errs.append("loaded every session: %d chars (budget %d) — see tools/kb.py budget" % (total, LOADED_MAX))
    for e in errs:
        print("ERROR " + e)
    for w in warns:
        print("warn  " + w)
    if not brief:
        print("%d notes, %d errors, %d warnings" % (len(all_notes), len(errs), len(warns)))
    return 1 if errs else 0


# ---------------------------------------------------------------- aliases
def dormant_dirs():
    return [os.path.dirname(rel(p)) for p in notes()
            if os.path.basename(p) == "README.md" and front(p)[0].get("status") == "dormant"]


def alias_table():
    """(alias, path, summary, type) for notes that may be pointed at: current ones only — not historical / superseded /
    dormant notes, verbatim history, or anything under a dormant folder — and never a generic alias."""
    tab = []
    dorm = dormant_dirs()
    loaded = set(r for r, _ in loaded_files())
    for p in notes():
        meta, body, _ = front(p)
        d = os.path.dirname(rel(p))
        if rel(p) in loaded:        # already in every session's context
            continue
        if meta.get("status") in INDEX_SKIP_STATUS or meta.get("type") == "history" \
                or any(d == x or d.startswith(x + "/") for x in dorm):
            continue
        al = meta.get("aliases") or []
        if isinstance(al, str):
            al = [x.strip() for x in al.split(",") if x.strip()]
        for a in al:
            # Bare short numbers ("87") would fire on any count or percentage in a prompt.
            if len(a) >= 2 and not (a.isdigit() and len(a) < 3) and a.lower() not in GENERIC_ALIASES:
                tab.append((a, rel(p), meta.get("summary", ""), meta.get("type", ""), str(meta.get("updated", ""))))
    return tab


def cmd_aliases(args):
    text = " ".join(a for a in args if not a.startswith("--"))
    if not text:
        raw = sys.stdin.read()
        try:
            text = json.loads(raw).get("prompt", "")
        except Exception:
            text = raw
    if not text.strip():
        return 0
    hits = {}   # alias -> {path: score}
    for a, path, summ, typ, upd in alias_table():
        pat = r"(?<![\w.])" + re.escape(a) + r"(?![\w])" if re.match(r"^[\w.\-#]+$", a) else re.escape(a)
        # Short codes (V2, R1, L1, h4) must match their exact case and not be part of a longer name (Platform-V2).
        short = len(a) <= 3
        if short:
            pat = r"(?<![\w.\-/])" + re.escape(a) + r"(?![\w\-/])"
        if re.search(pat, text, 0 if short else re.I):
            key = re.sub(r"[^a-z0-9]", "", a.lower())
            score = (10 if key and key in re.sub(r"[^a-z0-9]", "", path.lower()) else 0) \
                + (5 if typ in ("index", "state") else 0)
            hits.setdefault(a, {})[path] = (max(score, hits.get(a, {}).get(path, (-1,))[0]), summ, upd)
    if not hits:
        return 0
    # Best note of each alias first (most specific alias first; within an alias: name in the path, state/index notes,
    # then the most recently updated), then second-best notes; POINTER_MAX lines, no note twice.
    ranked = {a: sorted(hits[a].items(), key=lambda kv: (-kv[1][0], kv[1][2]), reverse=False) for a in hits}
    for a in ranked:
        ranked[a].sort(key=lambda kv: kv[1][2], reverse=True)
        ranked[a].sort(key=lambda kv: -kv[1][0])
    shown, out = set(), []
    for rank in (0, 1):
        for a in sorted(hits, key=lambda x: (-len(x), x.lower())):
            if rank < len(ranked[a]):
                path, (_, summ, _) = ranked[a][rank]
                if path not in shown:
                    shown.add(path)
                    out.append("[gg-knowledge] '%s' → %s — %s" % (a, path, summ[:110]))
    for line in out[:POINTER_MAX]:
        print(line)
    return 0


# ---------------------------------------------------------------- recall
def snippet(text, terms, width=160):
    low = text.lower()
    i = min((low.find(t) for t in terms if low.find(t) >= 0), default=0)
    s = max(0, i - width // 2)
    return re.sub(r"\s+", " ", text[s:s + width]).strip()


def cmd_recall(args):
    days = None
    terms, no_tx, limit = [], False, 25
    it = iter(args)
    for a in it:
        if a == "--days":
            days = float(next(it, "30"))
        elif a == "--notes-only":
            no_tx = True
        elif a == "--limit":
            limit = int(next(it, "25"))
        else:
            terms.append(a.lower())
    if not terms:
        print("usage: kb.py recall TERM... [--days N] [--notes-only] [--limit N]")
        return 2
    print("== gg-knowledge notes (paragraphs containing all terms)")
    n = 0
    for p in notes():
        try:
            paras = open(p, encoding="utf-8").read().split("\n\n")
        except (OSError, UnicodeDecodeError):
            continue
        line = 1
        for para in paras:
            low = para.lower()
            if all(t in low for t in terms):
                print("%s:%d  %s" % (rel(p), line, snippet(para, terms)))
                n += 1
            line += para.count("\n") + 2
            if n >= limit:
                break
    if no_tx:
        return 0
    base = os.path.expanduser("~/.claude/projects")
    print("== this machine's Claude transcripts (user + assistant text; machine-local, never copy into git)")
    if not os.path.isdir(base):
        print("(none)")
        return 0
    cutoff = time.time() - days * 86400 if days else 0
    hits = []
    for dp, _, fns in os.walk(base):
        for fn in fns:
            if not fn.endswith(".jsonl"):
                continue
            fp = os.path.join(dp, fn)
            if os.path.getmtime(fp) < cutoff:
                continue
            try:
                fh = open(fp, encoding="utf-8", errors="replace")
            except OSError:
                continue
            with fh:
                for ln in fh:
                    if '"type":"user"' not in ln and '"type":"assistant"' not in ln and '"type": "user"' not in ln \
                            and '"type": "assistant"' not in ln:
                        continue
                    low = ln.lower()
                    if not all(t in low for t in terms):
                        continue
                    try:
                        d = json.loads(ln)
                    except ValueError:
                        continue
                    if d.get("isSidechain"):
                        continue
                    c = (d.get("message") or {}).get("content")
                    texts = [c] if isinstance(c, str) else [b.get("text", "") for b in (c or []) if isinstance(b, dict) and b.get("type") == "text"]
                    for t in texts:
                        if t and not t.startswith("<") and all(x in t.lower() for x in terms):
                            hits.append((d.get("timestamp", "")[:16], fn[:8], d.get("type"), snippet(t, terms, 220)))
    for ts, sid, role, s in sorted(hits, reverse=True)[:limit]:
        print("%s  %s  %-9s %s" % (ts, sid, role, s))
    if not hits:
        print("(no matches)")
    return 0


# ---------------------------------------------------------------- prs
# Repos whose PR numbers notes mention, from GG_PR_REPOS: "owner/repo=regex;owner/repo2=regex2" (the regex names the
# repo in a line, e.g. "acme/api=\\bapi\\b"). Empty = `kb.py prs` is off.
PR_REPOS = dict(x.split("=", 1) for x in os.environ.get("GG_PR_REPOS", "").split(";") if "=" in x)
PR_PATH_REPO = {}          # e.g. {"library/api/": "acme/api"}: a note's folder names its repo
PR_SKIP_NOTES = set()
PR_CACHE = os.path.join(ROOT, ".git", "gg-pr-states.json")      # machine-local, never committed
PR_OPENISH = re.compile(r"\b(open|draft|not merged|unmerged|not yet merged|CI pending|awaiting review)\b", re.I)
PR_DONE = re.compile(r"\b(merged|closed)\b", re.I)


def pr_refresh(max_age_h=0.0):
    """Fetch PR states with `gh` into PR_CACHE; skipped when the cache is younger than max_age_h. False if gh failed."""
    import subprocess
    if max_age_h and os.path.exists(PR_CACHE) and time.time() - os.path.getmtime(PR_CACHE) < max_age_h * 3600:
        return True
    out = {}
    for repo in PR_REPOS:
        try:
            r = subprocess.run(["gh", "pr", "list", "-R", repo, "--state", "all", "--limit", "200", "--json",
                                "number,state,mergedAt,closedAt,headRefOid"], capture_output=True, text=True, timeout=20)
            rows = json.loads(r.stdout) if r.returncode == 0 else None
        except Exception:
            rows = None
        if rows is None:
            return False
        out[repo] = {str(x["number"]): [x["state"], (x.get("mergedAt") or x.get("closedAt") or "")[:10], x["headRefOid"][:8]]
                     for x in rows}
    with open(PR_CACHE, "w", encoding="utf-8") as f:
        json.dump(out, f)
    return True


def pr_stale_lines():
    """[(path, line no, PR, repo, state, date)] — a live note says a PR is open, GitHub (cache) says it is not."""
    if not os.path.exists(PR_CACHE):
        return None
    states = json.load(open(PR_CACHE, encoding="utf-8"))
    dorm, hits = dormant_dirs(), []
    for p in notes():
        meta, body, n = front(p)
        d = os.path.dirname(rel(p))
        if meta.get("status") in INDEX_SKIP_STATUS or meta.get("type") == "history" \
                or any(d == x or d.startswith(x + "/") for x in dorm):
            continue
        if rel(p) in PR_SKIP_NOTES:
            continue
        first = n - len(body)
        home = next((r for pre, r in PR_PATH_REPO.items() if rel(p).startswith(pre)), None)
        for i, ln in enumerate(body):
            for m in re.finditer(r"#(\d{2,4})\b", ln):
                num = m.group(1)
                win = ln[max(0, m.start() - 30):m.end() + 60]
                if not PR_OPENISH.search(win) or PR_DONE.search(win):
                    continue
                named = [r for r, pat in PR_REPOS.items() if re.search(pat, ln, re.I) and num in states.get(r, {})]
                cands = named or ([home] if home and num in states.get(home, {}) else [r for r in states if num in states[r]])
                if cands and all(states[r][num][0] != "OPEN" for r in cands):
                    r = cands[0]
                    hits.append((rel(p), first + i + 1, num, r, states[r][num][0], states[r][num][1]))
    return hits


def cmd_prs(args):
    if not PR_REPOS:
        print("kb.py prs: set GG_PR_REPOS to enable (see the comment above PR_REPOS)")
        return 0
    if "--refresh" in args and not pr_refresh():
        print("kb.py prs: could not fetch PR states (is `gh` logged in?)")
        return 2
    if "--refresh-if-old" in args:
        pr_refresh(12)
    hits = pr_stale_lines()
    if hits is None:
        print("kb.py prs: no PR cache yet — run `kb.py prs --refresh`")
        return 0
    if "--count" in args:
        if hits:
            print(len(hits))
        return 0
    for path, ln, num, repo, st, date in hits:
        print("%s:%d  #%s is %s %s (%s) — the line reads as open" % (path, ln, num, st, date, repo))
    print("%d line(s) call a merged / closed PR open (cache: %s)" % (len(hits), time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(PR_CACHE)))))
    return 0


def cmd_catalog(args):
    sub = args[0].rstrip("/") + "/" if args else ""
    for p in notes():
        r = rel(p)
        if sub and not r.startswith(sub):
            continue
        meta, body, n = front(p)
        st = meta.get("status", "")
        print("%s (%d lines%s%s) — %s" % (r, n, ", " + st if st not in ("", "current", "active") else "",
                                          ", " + str(meta["updated"]) if meta.get("updated") else "", meta.get("summary") or title(body)))
    return 0


def main(argv):
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    cmds = {"index": cmd_index, "check": cmd_check, "aliases": cmd_aliases, "recall": cmd_recall, "catalog": cmd_catalog, "budget": cmd_budget, "prs": cmd_prs}
    if argv[0] not in cmds:
        print("unknown command %s" % argv[0])
        print(__doc__)
        return 2
    return cmds[argv[0]](argv[1:])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
