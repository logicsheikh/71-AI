"""Script-based language identification for Bangla (bn) and English (en)."""

from __future__ import annotations

import unicodedata

SUPPORTED_LANGUAGES = ("bn", "en")


def _is_letter(ch: str) -> bool:
    return unicodedata.category(ch).startswith("L")


def _is_bengali_letter(ch: str) -> bool:
    return "\u0980" <= ch <= "\u09ff" and _is_letter(ch)


def _is_latin_letter(ch: str) -> bool:
    if not _is_letter(ch):
        return False
    if ch.isascii():
        return True
    return "LATIN" in unicodedata.name(ch, "")


def analyze_script(text: str) -> dict[str, int | float]:
    """Count Bengali/Latin/other letters and compute their ratios."""
    bengali = latin = other = 0
    for ch in text:
        if not _is_letter(ch):
            continue
        if _is_bengali_letter(ch):
            bengali += 1
        elif _is_latin_letter(ch):
            latin += 1
        else:
            other += 1
    total = bengali + latin + other
    return {
        "bengali_letters": bengali,
        "latin_letters": latin,
        "other_letters": other,
        "total_letters": total,
        "bengali_ratio": (bengali / total) if total else 0.0,
        "latin_ratio": (latin / total) if total else 0.0,
    }


def detect_language(stats: dict[str, int | float]) -> str | None:
    """Return the dominant script language ('bn' or 'en'), or None."""
    bengali = int(stats["bengali_letters"])
    latin = int(stats["latin_letters"])
    if bengali == 0 and latin == 0:
        return None
    if bengali >= latin:
        return "bn"
    return "en"


def language_ratio(stats: dict[str, int | float], language: str) -> float:
    """Return the script ratio relevant to a declared language."""
    if language == "bn":
        return float(stats["bengali_ratio"])
    if language == "en":
        return float(stats["latin_ratio"])
    return 0.0


def min_ratio_key(language: str) -> str:
    """Return the dataset config threshold key for a language."""
    if language == "bn":
        return "min_bengali_ratio"
    if language == "en":
        return "min_latin_ratio"
    raise ValueError(f"unsupported language: {language}")
