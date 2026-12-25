"""RawItem -> Item: разбор, извлечение, валидация, дедупликация."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from pydantic import ValidationError

from .clean import clean_text
from .dedup import deduplicate, make_hash
from .dictionaries import BOT_LINK_MARKERS
from .extract import parse_pdf_block, parse_telegram_block, split_digest
from .models import Item, RawItem, Rejected

SEP = re.compile(r"➕{3,}")


@dataclass
class Result:
    items: list[Item] = field(default_factory=list)
    rejected: list[Rejected] = field(default_factory=list)
    duplicates: list[dict] = field(default_factory=list)
    filtered: list[Rejected] = field(default_factory=list)  # валидные, но не IT (it_only=True)
    stats: dict = field(default_factory=dict)


def _text(raw: RawItem) -> str:
    return raw.payload if isinstance(raw.payload, str) else raw.payload.get("text", "")


def _own_links(raw: RawItem) -> list[str]:
    links = raw.payload.get("links", []) if isinstance(raw.payload, dict) else []
    return [l for l in links if not any(m in l for m in BOT_LINK_MARKERS)]


def _blocks(raw: RawItem) -> tuple[list[tuple[str, str, str]], str | None]:
    """-> ([(external_id, текст блока, url)], причина отказа).

    Составные посты режутся по ➕➕➕, футер «⬅» отбрасывается, подборки стажировок
    («Подобрали для вас…») раскладываются на отдельные записи.
    """
    text = _text(raw)
    if not raw.source.startswith("telegram:"):
        return [(raw.external_id, text, raw.url)], None
    own = _own_links(raw)
    parts = [p for p in SEP.split(text) if p.strip() and "⬅" not in p]
    if not parts:
        return [], "пустой пост или только футер"
    out: list[tuple[str, str, str]] = []
    for part in parts:
        if "Подобрали для вас" in part:
            entries = split_digest(part)
            if not entries:
                return [], "digest_unparsed: подборка не разобралась на пары «название — описание»"
            # ссылки сопоставляем по порядку, только если их ровно столько же, сколько записей
            urls = own if len(own) == len(entries) else [raw.url] * len(entries)
            out += [(f"{raw.external_id}.{i}", f"📍 {t}\n\n{d}\n\n💼 #стажировка", urls[i - 1])
                    for i, (t, d) in enumerate(entries, 1)]
        else:
            out.append((raw.external_id, part, raw.url))
    if len(out) == 1 and "Подобрали для вас" not in parts[0]:
        return [(raw.external_id, out[0][1], own[0] if own else raw.url)], None
    if len(parts) > 1 or len(out) > 1:
        out = [(f"{raw.external_id}.{i}" if "." not in e else e, t, u) for i, (e, t, u) in enumerate(out, 1)]
    return out, None


def process(raws: list[RawItem], *, dedup: bool = True, it_only: bool = False) -> Result:
    res = Result()
    n_blocks = 0
    for raw in raws:
        blocks, error = _blocks(raw)
        if error:
            res.rejected.append(Rejected(source=raw.source, external_id=raw.external_id, url=raw.url,
                                         stage="split", reason=error, raw_text=clean_text(_text(raw))[:300]))
            continue
        for ext_id, block, url in blocks:
            n_blocks += 1
            parser = parse_telegram_block if raw.source.startswith("telegram:") else parse_pdf_block
            fields = parser(block)
            if fields is None:
                res.rejected.append(Rejected(source=raw.source, external_id=ext_id, url=raw.url, stage="extract",
                                             reason="not_vacancy: нет хэштегов/оплаты/контакта", raw_text=clean_text(block)[:300]))
                continue
            try:
                item = (Item(
                    source=raw.source, external_id=ext_id, url=url,
                    published_at=raw.published_at or raw.fetched_at,
                    hash=make_hash(fields["title"], fields["company"], fields["description"], fields.get("contact_hash")),
                    **fields,
                ))
                if it_only and "it" not in item.tags:
                    res.filtered.append(Rejected(source=raw.source, external_id=ext_id, url=raw.url, stage="filter",
                                                 reason="not_it: не IT-вакансия", raw_text=f"{item.title} | {item.description[:200]}"))
                    continue
                res.items.append(item)
            except ValidationError as e:
                why = "; ".join(f"{'.'.join(map(str, x['loc'])) or 'item'}: {x['msg']}" for x in e.errors())
                res.rejected.append(Rejected(source=raw.source, external_id=ext_id, url=raw.url, stage="validate",
                                             reason=why, raw_text=clean_text(block)[:300]))
    n_valid = len(res.items) + len(res.filtered)
    if dedup:
        res.items, res.duplicates = deduplicate(res.items)
    res.stats = {
        "raw_records": len(raws), "blocks": n_blocks, "valid": n_valid,
        "rejected": len(res.rejected), "not_it": len(res.filtered), "duplicates": len(res.duplicates),
        "unique_items": len(res.items),
    }
    return res
