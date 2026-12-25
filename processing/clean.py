"""Очистка текста: HTML, эмодзи, пробелы, персональные данные."""
from __future__ import annotations

import html
import re
import unicodedata

EMOJI_RE = re.compile(
    "[\U0001F000-\U0001FAFF\u2190-\u21FF\u2300-\u23FF\u25A0-\u27BF\u2900-\u297F"
    "\u2B00-\u2BFF\u3030\u303D\u00A9\u00AE\uFE0F\u200D\u20E3\u2043]+"
)
TAG_RE = re.compile(r"<[^>]+>")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
HANDLE_RE = re.compile(r"(?<![\w/])@[A-Za-z0-9_]{4,}")
PHONE_RE = re.compile(r"\+?\d[\d\s\-()]{8,}\d")


def strip_emoji(s: str) -> str:
    return EMOJI_RE.sub("", s)


def _mask_phone(m: re.Match) -> str:
    return "[телефон]" if sum(c.isdigit() for c in m.group()) >= 10 else m.group()


def redact_pii(s: str) -> str:
    """План проекта: никаких персональных данных — маскируем контакты."""
    s = EMAIL_RE.sub("[email]", s)
    s = HANDLE_RE.sub("[контакт]", s)
    return PHONE_RE.sub(_mask_phone, s)


def clean_text(s: str, *, emoji: bool = True) -> str:
    s = html.unescape(s or "")
    s = TAG_RE.sub(" ", s)
    s = unicodedata.normalize("NFC", s).replace("\u00a0", " ").replace("\r", "")
    if emoji:
        s = strip_emoji(s)
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r" *\n *", "\n", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def norm_key(s: str | None) -> str:
    """Ключ для сравнения: нижний регистр, ё->е, только буквы/цифры."""
    s = (s or "").lower().replace("ё", "е")
    return re.sub(r"[\W_]+", " ", s).strip()
