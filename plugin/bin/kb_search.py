#!/usr/bin/env python3
"""`kb search`: SQLite FTS5 (BM25) over the knowledge notes, fragments included.

  kbsearch.py [--root DIR] [--db PATH] [-n 8] [--detail] <query words...>

Index is rebuilt when any note is newer than the db (fast: ~400 files). Identifiers such as IPs (10.0.0.12), PR
numbers (#749), serials and paths stay whole tokens. Output per hit: path, updated, summary (+ snippet with --detail).
"""
import os, re, sqlite3, sys

ROOT_DEFAULT = os.environ.get("GG_KNOWLEDGE") or os.path.abspath(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", ".."))
SKIP_DIRS = {".git", "__pycache__", "node_modules"}
SKIP_FILES = {"INDEX.md"}


def notes(root):
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
        for f in files:
            if f.endswith(".md") and f not in SKIP_FILES and not (f == "map.md" and "/library/" in d + "/"):
                yield os.path.join(d, f)


def front(text):
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    meta = {}
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
        text = text[m.end():]
    return meta, text


def build(root, db):
    con = sqlite3.connect(db)
    con.execute("DROP TABLE IF EXISTS n")
    con.execute("CREATE VIRTUAL TABLE n USING fts5(path UNINDEXED, updated UNINDEXED, summary, aliases, title, body, "
                "tokenize=\"unicode61 tokenchars '.-_#/:@'\")")
    rows = []
    for p in notes(root):
        try:
            t = open(p, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        meta, body = front(t)
        title = next((l[2:] for l in body.splitlines() if l.startswith("# ")), "")
        rows.append((os.path.relpath(p, root), meta.get("updated", ""), meta.get("summary", ""),
                     meta.get("aliases", ""), title, body))
    con.executemany("INSERT INTO n VALUES (?,?,?,?,?,?)", rows)
    con.commit()
    return con


def stale(root, db):
    if not os.path.exists(db):
        return True
    t = os.path.getmtime(db)
    return any(os.path.getmtime(p) > t for p in notes(root))


def query_expr(words):
    out = []
    for w in words:
        w = w.strip()
        if not w:
            continue
        out.append('"' + w.replace('"', '""') + '"')
    return " OR ".join(out)


def main(a):
    root, db, n, detail = ROOT_DEFAULT, None, 8, False
    words = []
    i = 0
    while i < len(a):
        if a[i] == "--root": root = a[i + 1]; i += 2; continue
        if a[i] == "--db": db = a[i + 1]; i += 2; continue
        if a[i] == "-n": n = int(a[i + 1]); i += 2; continue
        if a[i] == "--detail": detail = True; i += 1; continue
        words.append(a[i]); i += 1
    db = db or os.path.join(os.path.expanduser("~/.cache"), "gg-kb-" + re.sub(r"\W", "_", root) + ".sqlite")
    os.makedirs(os.path.dirname(db), exist_ok=True)
    con = build(root, db) if stale(root, db) else sqlite3.connect(db)
    if not words:
        sys.exit("usage: kbsearch.py <query words>")
    q = query_expr(sum((w.split() for w in words), []))
    # weights: summary 4, aliases 6, title 3, body 1
    sql = ("SELECT path, updated, summary, snippet(n, 5, '[', ']', ' … ', 12) FROM n WHERE n MATCH ? "
           "ORDER BY bm25(n, 0, 0, 4.0, 6.0, 3.0, 1.0) LIMIT ?")
    for path, upd, summ, snip in con.execute(sql, (q, n)):
        print(f"{path}  ({upd or '-'})  {summ[:110]}")
        if detail:
            print("    " + snip.replace("\n", " ")[:300])


if __name__ == "__main__":
    main(sys.argv[1:])
