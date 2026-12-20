"""Redaction, inert rendering of stored text, and path confinement."""
import os
import re
from pathlib import Path

SECRETS = [re.compile(p, re.S) for p in (
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)",
    r"\b(?:gh[pousr]_[A-Za-z0-9]{16,}|github_pat_\w{20,}|sk-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}|"
    r"AIza[0-9A-Za-z_-]{30,}|xox[abprs]-[A-Za-z0-9-]{10,})",
    r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}",
    r"(?<=://)[^/\s:@]+:[^/\s@]+(?=@)",
    r"(?i)\b(?:password|passwd|secret|token|api[_-]?key|authorization)\b\s*[:=]\s*(?:bearer\s+)?"
    r"(?!\[redacted\])[^\s,;`\"']{6,}",
    r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")]


def redact(text):
    """Best effort: known credential shapes and e-mail addresses. Not a guarantee."""
    for pattern in SECRETS:
        text = pattern.sub("[redacted]", text)
    return text


def inert(value):
    """Stored text must not create wiki links or close a generated block."""
    if isinstance(value, str):
        return re.sub(r"\[(?=\[)", "[ ", value.replace("<!--", "<! --"))
    if isinstance(value, list):
        return [inert(v) for v in value]
    if isinstance(value, dict):
        return {k: inert(v) for k, v in value.items()}
    return value


def clean(value, limit=400):
    """One line of agent-supplied text, redacted, inert and bounded."""
    return inert(redact(" ".join(str(value).replace("\x00", "").split())))[:limit]


def slug(name):
    return re.sub(r"[^\w]+", "-", name.lower()).strip("-_") or "project"


def safe_name(name):
    """A project name usable as a single folder name on every platform."""
    name = re.sub(r'[\\/:*?"<>|#^\[\]\x00-\x1f]', "-", str(name)).strip(" .")
    if not name or name.upper() in {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(10)),
                                    *(f"LPT{i}" for i in range(10))}:
        raise ValueError("not a usable project name")
    return name[:100]


def under(path, parent):
    return path == parent or parent in path.parents


def confine(root, relative):
    """Resolve a note path inside root, refusing traversal, symlink escapes and hidden entries."""
    text = str(relative or "").strip().replace("\\", "/")
    if not text or "\x00" in text or os.path.isabs(text) or re.match(r"[A-Za-z]:", text):
        raise ValueError("note path must be relative to the project folder")
    root = Path(root).resolve()
    full = (root / text).resolve()
    if full == root or root not in full.parents:
        raise ValueError("note path leaves the project folder")
    if any(part.startswith(".") for part in full.relative_to(root).parts):
        raise ValueError("hidden files are not accessible")
    if full.suffix.lower() != ".md":
        raise ValueError("only Markdown notes (.md) are accessible")
    return full
