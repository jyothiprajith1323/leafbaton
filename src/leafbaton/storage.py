"""Atomic files, generated notes, sections and revisions."""
import hashlib
import json
import os
import re
import time
from contextlib import suppress
from pathlib import Path

from .safety import confine, redact

END = "<!-- leafbaton:end (text below this line is yours and is kept) -->"
NOTE_LIMIT = 200_000


def retrying(action, seconds=5.0):
    """Windows briefly refuses to open or replace a file another process is using. Wait it out."""
    deadline = time.monotonic() + seconds
    while True:
        try:
            return action()
        except PermissionError:
            if os.name != "nt" or time.monotonic() > deadline:
                raise
            time.sleep(0.02)


def atomic(path, text, mode=None, durable=True, *, guard=None):
    """Replace a file atomically. Run guard just before publishing; rebuildable views may skip syncing."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if mode is None:
        mode = path.stat().st_mode & 0o777 if path.exists() else 0o600
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)
        if durable:
            handle.flush()
            os.fsync(handle.fileno())

    def replace():
        if guard is not None:
            guard()
        os.replace(temporary, path)

    try:
        retrying(replace)
    except BaseException:
        with suppress(OSError):
            temporary.unlink(missing_ok=True)
        raise


def load_json(path, default=None):
    # A file we cannot read is not a missing file: returning the default would overwrite it.
    try:
        return json.loads(retrying(lambda: Path(path).read_text(encoding="utf-8")))
    except (FileNotFoundError, ValueError):
        if default is None:
            raise
        return default


def read_text(path):
    def read():
        with open(path, encoding="utf-8", errors="replace", newline="") as handle:
            return handle.read()

    return retrying(read)


def revision(text):
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def sections(text):
    """[(heading, level, body start, body end)], ignoring headings inside code fences."""
    found, position, fence = [], 0, False
    for line in text.splitlines(keepends=True):
        if line.lstrip().startswith(("```", "~~~")):
            fence = not fence
        match = None if fence else re.match(r"(#{1,6})[ \t]+\S", line)
        if match:
            found.append((line.strip(), len(match[1]), position, position + len(line)))
        position += len(line)
    result = []
    for index, (title, level, _, start) in enumerate(found):
        end = next((h[2] for h in found[index + 1:] if h[1] <= level), len(text))
        result.append((title, level, start, end))
    return result


def write_generated(config, path, body, tail="\n## Notes\n\n", volatile=None):
    """Replace only the generated head of a note. A hand-edited head is never overwritten."""
    path = Path(path)
    ledger = config.state / "blocks.json"
    block = body.rstrip() + "\n\n" + END
    digest = hashlib.sha256(block.encode()).hexdigest()

    def same(a, b):
        return a == b or bool(volatile) and re.sub(volatile, "", a) == re.sub(volatile, "", b)

    with config.lock("vault"):
        hashes = load_json(ledger, {})
        key = str(path)
        for _ in range(3):
            keep, before, current = tail, None, None
            # Hashes we may find on disk. Two while a write is in flight, so a killed writer is not
            # later mistaken for a person editing the note.
            known = hashes.get(key)
            if path.exists():
                before = read_text(path)
                head, marker, rest = before.partition(END)
                current = hashlib.sha256((head + marker).encode()).hexdigest()
                if not marker or (known and current != digest and current not in known):
                    side = path.with_name(path.stem + " (pending update).md")
                    note = (f"> `{path.name}` was edited by hand above its marker, so it was not "
                            f"overwritten.\n\n{block}\n")
                    if not side.exists() or not same(read_text(side), note):
                        atomic(side, note, 0o644, durable=False)
                    return False
                keep = "\n" + rest.lstrip("\n") if rest.lstrip("\n") else ""
                if known and current in known and same(head + marker, block):
                    return True
                if read_text(path) != before:
                    continue  # edited while we were preparing
            hashes[key] = [h for h in (current, digest) if h]
            atomic(ledger, json.dumps(hashes, indent=1), durable=False)
            atomic(path, block + "\n" + keep, 0o644, durable=False)
            hashes[key] = [digest]
            atomic(ledger, json.dumps(hashes, indent=1), durable=False)
            return True
    return False


class Conflict(ValueError):
    """The note changed since the caller read it, or the write is not allowed."""


def read_note(config, folder, name):
    path = confine(folder, name)
    with config.lock("vault", shared=True):
        if not path.is_file():
            raise ValueError(f"no note named {name}")
        text = read_text(path)
    return {"note": name, "revision": revision(text), "content": text[:NOTE_LIMIT],
            "truncated": len(text) > NOTE_LIMIT,
            "sections": {title: revision(text[start:end]) for title, _, start, end in sections(text)}}


def write_note(config, folder, name, content, mode="append", base_revision=None):
    """create: new notes only. append: always safe. replace: needs the revision that was read."""
    path = confine(folder, name)
    content = redact(content)
    if len(content) > NOTE_LIMIT:
        raise ValueError("content is too large")
    with config.lock("vault"):
        text = read_text(path) if path.is_file() else None
        if mode == "create":
            if text is not None:
                raise Conflict("the note already exists: append, or update a section")
            new = content
        elif mode == "append":
            new = content if text is None else text + ("" if text.endswith("\n") or not text else "\n") + content
        elif mode == "replace":
            if text is None:
                raise ValueError(f"no note named {name}")
            if END in text:
                raise Conflict("this note has a generated section: use save_checkpoint, or append")
            if base_revision != revision(text):
                raise Conflict("the note changed or base_revision is missing: read it again")
            new = content
        else:
            raise ValueError("mode must be create, append or replace")
        atomic(path, new, 0o644 if text is None else None)
    return {"note": name, "revision": revision(new)}


def update_section(config, folder, name, heading, content, base_revision):
    path = confine(folder, name)
    content = redact(content)
    with config.lock("vault"):
        if not path.is_file():
            raise ValueError(f"no note named {name}")
        text = read_text(path)
        want = str(heading).strip()
        hits = [s for s in sections(text) if want in (s[0], s[0].lstrip("#").strip())]
        if len(hits) != 1:
            raise ValueError(f"heading matches {len(hits)} sections; name exactly one")
        _, level, start, end = hits[0]
        if END in text and start <= text.index(END):
            raise Conflict("that section is generated: use save_checkpoint")
        if base_revision != revision(text[start:end]):
            raise Conflict("the section changed since you read it: read the note again")
        body = content.strip("\n")
        if END in body or any(s[1] <= level for s in sections(body)):
            raise ValueError("content may not add a heading of the same or a higher level")
        new = text[:start] + "\n" + body + "\n" + ("\n" + text[end:] if end < len(text) else "")
        atomic(path, new)
        after = next(s for s in sections(new) if s[2] == start)
    return {"note": name, "revision": revision(new), "section_revision": revision(new[after[2]:after[3]])}
