"""Sanitize cluster-controlled text before it reaches the model.

Redaction is best effort: it catches common credential shapes, not every possible secret.
Patterns avoid unbounded overlapping repeats because they run on untrusted input.
"""

from __future__ import annotations

import re
from typing import Any

MASK = "[REDACTED]"

_ANSI = re.compile(r"\x1b(?:\[[0-?]{0,32}[ -/]{0,8}[@-~]|[@-Z\\-_])")
# C0/C1 controls except tab and newline, plus zero-width and bidi override characters.
_CONTROL = re.compile(
    "[\\x00-\\x08\\x0b-\\x1f\\x7f-\\x9f\\u200b-\\u200f\\u202a-\\u202e"
    "\\u2060-\\u2064\\u2066-\\u2069\\ufeff]"
)
_PEM_BEGIN = re.compile(r"-----BEGIN [A-Z ]{0,32}PRIVATE KEY-----")
_PEM_END = re.compile(r"-----END [A-Z ]{0,32}PRIVATE KEY-----")

_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{4,}(?:\.[A-Za-z0-9_-]*)?"), MASK),
    (re.compile(r"(?i)\b(bearer\s{1,4})[A-Za-z0-9._~+/=-]{8,}"), rf"\g<1>{MASK}"),
    (re.compile(r"(?i)\b(basic\s{1,4})[A-Za-z0-9+/=]{16,}"), rf"\g<1>{MASK}"),
    (re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"), MASK),
    (re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"), MASK),
    (re.compile(r"\bglpat-[A-Za-z0-9_-]{16,}"), MASK),
    (re.compile(r"\bxox[abeoprs]-[A-Za-z0-9-]{10,}"), MASK),
    (re.compile(r"\bAIza[A-Za-z0-9_-]{30,}"), MASK),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"), MASK),
    # scheme://user:password@host
    (re.compile(r"(://[^\s:/@]{0,128}:)[^\s/@]{1,256}(@)"), rf"\g<1>{MASK}\g<2>"),
    # password=..., "client_secret": "...", DB_TOKEN='...'
    (
        re.compile(
            r"(?i)((?:password|passwd|passphrase|pwd|secret|token|credential|"
            r"api[_-]?key|access[_-]?key|private[_-]?key)"
            r"[\w.-]{0,32}(?:\\?[\"'])?\s{0,3}[:=]\s{0,3})"
            r"(?!\[REDACTED\])"
            r"(?:\\\"[^\"\\\n]*(?:\\\")?|\"[^\"\n]*\"?|'[^'\n]*'?|[^\s,;&}\])\"']+)"
        ),
        rf"\g<1>{MASK}",
    ),
)


def _redact_pem(text: str) -> str:
    """Mask private key blocks, including ones cut off at either edge of a log window."""
    out: list[str] = []
    pos = 0
    first_end = _PEM_END.search(text)
    first_begin = _PEM_BEGIN.search(text)
    if first_end and (first_begin is None or first_end.start() < first_begin.start()):
        out.append(MASK)
        pos = first_end.end()
    while begin := _PEM_BEGIN.search(text, pos):
        out.append(text[pos : begin.start()])
        out.append(MASK)
        end = _PEM_END.search(text, begin.end())
        pos = end.end() if end else len(text)
    out.append(text[pos:])
    return "".join(out)


def strip_control(text: str) -> str:
    return _CONTROL.sub("", _ANSI.sub("", text))


def strip_all(value: Any) -> Any:
    """Strip control sequences from every string of a decoded JSON value, keys included."""
    if isinstance(value, str):
        return strip_control(value)
    if isinstance(value, list):
        return [strip_all(item) for item in value]
    if isinstance(value, dict):
        return {strip_control(key): strip_all(item) for key, item in value.items()}
    return value


def redact(text: str) -> str:
    """Strip control sequences and mask credentials."""
    text = _redact_pem(strip_control(text))
    for pattern, replacement in _PATTERNS:
        text = pattern.sub(replacement, text)
    return text


def clean(value: object, max_length: int = 1024) -> str | None:
    """Sanitize a short cluster-controlled field such as an event message."""
    if value is None:
        return None
    # Bound the work, then redact before cutting so a secret is not split.
    text = redact(str(value)[: max_length * 8])
    return text if len(text) <= max_length else text[:max_length] + "...[truncated]"
