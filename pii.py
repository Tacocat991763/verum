# SPDX-License-Identifier: AGPL-3.0-only
"""Remove common secrets and personal details before text is stored for upload.

Pattern matching only: it will miss names and details written in ordinary sentences.
"""
import getpass
import re

PATTERNS = [
    ("PRIVATE_KEY", r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)"),
    ("KEY", r"\b(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,}|xox[abprs]-[A-Za-z0-9-]{10,}|hkt?_[A-Za-z0-9]{20,})"),
    ("TOKEN", r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"),
    ("BEARER", r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{12,}"),
    ("SECRET", r"(?i)\b\w*(?:password|passwd|secret|token|api[_-]?key)\w*[\"']?\s*[:=]\s*[\"']?[^\s\"',;]{4,}"),
    ("URL_LOGIN", r"(?<=://)[^/\s:@]+:[^/\s@]+(?=@)"),
    ("EMAIL", r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b"),
    ("IP", r"\b(?:\d{1,3}\.){3}\d{1,3}\b"),
    ("PHONE", r"(?<![\w.])(?:\+\d{1,3}[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]\d{3}[ .-]\d{4}(?![\w.])"),
    ("CARD", r"\b(?:\d[ -]?){13,19}\b"),
    ("HOME", r"(?<=/home/)[^/\s\"']+|(?<=/Users/)[^/\s\"']+|(?<=\\Users\\)[^\\\s\"']+"),
]
COMPILED = [(label, re.compile(p, re.S)) for label, p in PATTERNS]


def redact(text, extra_words=()):
    """Return (clean_text, number_removed). Errors are raised so nothing unfiltered is sent."""
    removed = 0
    for label, pattern in COMPILED:
        text, n = pattern.subn(f"[{label}]", text)
        removed += n
    for word in [*extra_words, getpass.getuser()]:
        word = word.strip()
        if len(word) > 2:
            text, n = re.subn(re.escape(word), "[PRIVATE]", text, flags=re.I)
            removed += n
    return text, removed
