"""Text normalization helpers (Unicode NFC, whitespace, control characters)."""

from __future__ import annotations

import re
import unicodedata

# Format characters used inside words in Bangla (zero-width non-joiner/joiner).
_KEEP_FORMAT = {"\u200c", "\u200d"}
_SPACE_RE = re.compile(r"[\u00a0\u1680\u2000-\u200a\u202f\u205f\u3000]")
_HSPACE_RE = re.compile(r"[ \t\f\v]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")


def normalize_text(text: str) -> str:
    """Normalize text for model training while preserving Bangla orthography.

    - Unicode NFC normalization (also applied again after character removals).
    - CRLF/CR to LF; special Unicode spaces to ASCII space.
    - Removes zero-width space / BOM and control/format characters except
      newline, tab, and Bangla ZWNJ/ZWJ.
    - Collapses repeated horizontal whitespace, strips each line, collapses
      runs of 3+ newlines to one blank line.
    """
    if not isinstance(text, str):
        return ""
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _SPACE_RE.sub(" ", text)
    text = text.replace("\u200b", "").replace("\ufeff", "")
    chars: list[str] = []
    for ch in text:
        if ch in ("\n", "\t"):
            chars.append(ch)
            continue
        category = unicodedata.category(ch)
        if category in ("Cc", "Cf") and ch not in _KEEP_FORMAT:
            continue
        chars.append(ch)
    text = "".join(chars)
    lines = [_HSPACE_RE.sub(" ", line).strip() for line in text.split("\n")]
    text = "\n".join(lines)
    text = _MULTI_NEWLINE_RE.sub("\n\n", text)
    return unicodedata.normalize("NFC", text.strip())
