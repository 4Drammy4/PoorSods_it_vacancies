"""Дедупликация: точная по хэшу, нечёткая по заголовку + компании + описанию (rapidfuzz)."""
from __future__ import annotations

import hashlib
from collections import defaultdict

from rapidfuzz import fuzz

from .clean import norm_key
from .models import Item


def make_hash(title: str, company: str | None, description: str, contact: str | None = None) -> str:
    key = "|".join((norm_key(title), norm_key(company), norm_key(description), contact or ""))
    return hashlib.sha256(key.encode()).hexdigest()


def _rank(it: Item):
    """Какую копию оставить: заполненнее и раньше опубликованная."""
    filled = sum(v not in (None, "", []) for v in it.model_dump().values())
    return (-filled, it.published_at.timestamp() if it.published_at else float("inf"))


def deduplicate(items: list[Item], *, title_threshold: float = 90, desc_threshold: float = 80):
    """-> (уникальные, [{'hash','duplicate_of','kind','score','source','external_id'}])."""
    dups: list[dict] = []
    kept: dict[str, Item] = {}
    order = {id(it): n for n, it in enumerate(items)}
    for it in sorted(items, key=_rank):  # лучший экземпляр идёт первым
        if it.hash in kept:
            dups.append(_dup(it, kept[it.hash], "exact", 100))
            continue
        kept[it.hash] = it

    unique: list[Item] = []
    buckets: dict[str, list[Item]] = defaultdict(list)  # блокировка по компании
    for it in kept.values():
        bucket = buckets[norm_key(it.company)]
        twin = None
        for other in bucket:
            if _different_origin(it, other):
                continue
            t = fuzz.token_set_ratio(norm_key(it.title), norm_key(other.title))
            if t < title_threshold:
                continue
            d = _desc_similarity(it.description, other.description)
            if d >= desc_threshold:
                twin, score = other, round((t + d) / 2, 1)
                break
        if twin:
            dups.append(_dup(it, twin, "fuzzy", score))
        else:
            bucket.append(it)
            unique.append(it)
    unique.sort(key=lambda it: order[id(it)])  # сохраняем исходный порядок
    return unique, dups


def _own_url(it: Item) -> str | None:
    return None if it.url.startswith(("https://t.me", "http://t.me", "file://")) else it.url


def _different_origin(a: Item, b: Item) -> bool:
    """Разные авторы или разные ссылки «подать заявку» — это разные объявления, даже если текст похож."""
    if a.contact_hash and b.contact_hash and a.contact_hash != b.contact_hash:
        return True
    ua, ub = _own_url(a), _own_url(b)
    return bool(ua and ub and ua != ub)


def _desc_similarity(a: str, b: str) -> float:
    """Репост с дописанным абзацем = подмножество слов -> token_set; для коротких текстов строже."""
    a, b = norm_key(a), norm_key(b)
    if not a and not b:
        return 100
    if min(len(a), len(b)) >= 60:
        return fuzz.token_set_ratio(a, b)
    return fuzz.token_sort_ratio(a, b)


def _dup(it: Item, of: Item, kind: str, score: float) -> dict:
    return {
        "hash": it.hash, "duplicate_of": of.hash, "kind": kind, "score": score,
        "source": it.source, "external_id": it.external_id, "title": it.title,
        "kept_external_id": of.external_id,
    }
