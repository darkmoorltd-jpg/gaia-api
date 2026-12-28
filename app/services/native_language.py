"""Canonical language routing for GAIA's native-language voice pipeline.

This module normalizes provider labels and UI locale tags. It does not claim
that a language was correctly recognized; recognition quality must be measured
against independently labelled audio by the native-speaker evaluation suite.
"""
from typing import Optional

LANGUAGE_NAMES = {
    "en": "English",
    "ha": "Hausa",
    "yo": "Yoruba",
    "ig": "Igbo",
    "pcm": "Nigerian Pidgin",
    "fr": "French",
    "sw": "Kiswahili",
}

ALIASES = {
    "english": "en", "hausa": "ha", "yoruba": "yo", "igbo": "ig",
    "nigerian pidgin": "pcm", "pidgin": "pcm", "pcm": "pcm",
    "french": "fr", "swahili": "sw", "kiswahili": "sw",
}

# Whisper's language parameter accepts standard language codes. Pidgin is not
# a distinct Whisper language code, so leave it in auto-detect mode.
WHISPER_LANGUAGE_CODES = {"en", "ha", "yo", "ig", "fr", "sw"}


def canonical_language_code(value: Optional[str], default: Optional[str] = None) -> Optional[str]:
    if not value:
        return default
    key = value.strip().lower().replace("_", "-")
    base = key.split("-", 1)[0]
    return ALIASES.get(key) or ALIASES.get(base) or (base if base in LANGUAGE_NAMES else default)


def language_name(value: Optional[str], default: str = "English") -> str:
    code = canonical_language_code(value)
    return LANGUAGE_NAMES.get(code, default) if code else default


def whisper_language_hint(value: Optional[str]) -> Optional[str]:
    code = canonical_language_code(value)
    return code if code in WHISPER_LANGUAGE_CODES else None


def detected_language_from_provider(value: Optional[str]) -> Optional[str]:
    return canonical_language_code(value)
