"""Search over project notes. SQLite FTS5 index updated incrementally; linear scan if unavailable."""
import contextlib
import os
import re
import sqlite3

from .safety import redact
from .storage import read_text

MAX_NOTE = 400_000


def _notes(root):
    """(relative path, mtime_ns, size) without following symlinked directories."""
    stack = [root]
    while stack:
        directory = stack.pop()
        with contextlib.suppress(OSError), os.scandir(directory) as entries:
            for entry in entries:
                if entry.name.startswith("."):
                    continue
                if entry.is_dir(follow_symlinks=False):
                    stack.append(entry.path)
                elif entry.name.lower().endswith(".md") and entry.is_file(follow_symlinks=False):
                    info = entry.stat(follow_symlinks=False)
                    yield os.path.relpath(entry.path, root).replace(os.sep, "/"), info.st_mtime_ns, info.st_size


def _terms(query):
    return [t for t in re.findall(r"\w+", query.lower()) if t][:12]


def _snippet(text, terms):
    low = text.lower()
    at = min((low.find(t) for t in terms if t in low), default=0)
    return redact(" ".join(text[max(0, at - 80):at + 220].split()))


def _index(config):
    database = sqlite3.connect(config.state / "search.db", timeout=20)
    database.execute("CREATE TABLE IF NOT EXISTS files(id INTEGER PRIMARY KEY, path TEXT UNIQUE, "
                     "mtime INTEGER, size INTEGER)")
    database.execute("CREATE VIRTUAL TABLE IF NOT EXISTS notes USING fts5(path UNINDEXED, body)")
    known = {p: (i, m, s) for i, p, m, s in database.execute("SELECT id, path, mtime, size FROM files")}
    root = config.vault / "Projects"
    seen = set()
    for path, mtime, size in _notes(root):
        if size > MAX_NOTE:
            continue
        seen.add(path)
        row = known.get(path)
        if row and row[1:] == (mtime, size):
            continue
        # A note keeps one row id in both tables: deleting by path would scan the whole index.
        if row:
            database.execute("DELETE FROM notes WHERE rowid = ?", row[:1])
            database.execute("UPDATE files SET mtime = ?, size = ? WHERE id = ?", (mtime, size, row[0]))
            number = row[0]
        else:
            number = database.execute("INSERT INTO files(path, mtime, size) VALUES (?, ?, ?)",
                                      (path, mtime, size)).lastrowid
        database.execute("INSERT INTO notes(rowid, path, body) VALUES (?, ?, ?)", (number, path, read_text(root / path)))
    for gone in set(known) - seen:
        database.execute("DELETE FROM notes WHERE rowid = ?", known[gone][:1])
        database.execute("DELETE FROM files WHERE id = ?", known[gone][:1])
    database.commit()
    return database


def search(config, query, project=None, limit=10, offset=0):
    terms = _terms(query)
    if not terms:
        raise ValueError("the query has no searchable words")
    limit, offset = max(1, min(int(limit), 50)), max(0, int(offset))
    prefix = f"{project}/" if project else ""
    root = config.vault / "Projects"
    try:
        with config.lock("search"), contextlib.closing(_index(config)) as database:
            match = " AND ".join(f'"{t}"' for t in terms)
            rows = database.execute(
                "SELECT path, body FROM notes WHERE notes MATCH ? AND substr(path, 1, ?) = ? "
                "ORDER BY rank LIMIT ? OFFSET ?", (match, len(prefix), prefix, limit + 1, offset)).fetchall()
    except sqlite3.Error:
        rows, skipped = [], 0
        for path, _, size in sorted(_notes(root)):
            if not path.startswith(prefix) or size > MAX_NOTE:
                continue
            body = read_text(root / path)
            if all(t in body.lower() for t in terms):
                if skipped < offset:
                    skipped += 1
                else:
                    rows.append((path, body))
                    if len(rows) > limit:
                        break
    hits = [{"project": p.split("/", 1)[0], "note": p.split("/", 1)[1], "snippet": _snippet(b, terms)}
            for p, b in rows[:limit] if "/" in p]
    return {"results": hits, "next_offset": offset + limit if len(rows) > limit else None}
