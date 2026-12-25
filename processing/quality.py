"""Метрики качества: покрытие полей, причины отказов, ручная разметка выборки из 100 записей."""
from __future__ import annotations

import random
from collections import Counter

import pandas as pd

from .pipeline import Result

FIELDS = ["company", "city", "salary_min", "level", "work_format"]
LABEL_FIELDS = ["title", "company", "city", "salary", "level", "work_format"]


def items_df(res: Result) -> pd.DataFrame:
    df = pd.DataFrame([i.model_dump() for i in res.items])
    if not df.empty:
        df["tags"] = df["tags"].map(lambda t: ", ".join(t))
    return df


def coverage(res: Result) -> dict[str, float]:
    n = len(res.items) or 1
    return {f: round(sum(getattr(i, f) not in (None, "") for i in res.items) / n * 100, 1) for f in FIELDS}


def report_md(res: Result) -> str:
    s = res.stats
    reasons = Counter(r.reason.split(":")[0] for r in res.rejected)
    kinds = Counter(d["kind"] for d in res.duplicates)
    cov = coverage(res)
    n_intern = sum("internship" in i.tags for i in res.items)
    n_intern_it = sum("internship" in i.tags and "it" in i.tags for i in res.items)
    it_share = round(sum("it" in i.tags for i in res.items) / (len(res.items) or 1) * 100, 1)
    lines = [
        "# Отчёт о качестве обработки", "",
        "## Воронка", "",
        "| Этап | Записей |", "|---|---|",
        f"| Сырых записей (RawItem) | {s['raw_records']} |",
        f"| Вакансий после разбиения постов | {s['blocks']} |",
        f"| Прошли валидацию | {s['valid']} |",
        f"| Отклонено (rejected) | {s['rejected']} |",
        f"| Отфильтровано как не-IT | {s['not_it']} |",
        f"| Дубликатов удалено | {s['duplicates']} (точных: {kinds.get('exact', 0)}, нечётких: {kinds.get('fuzzy', 0)}) |",
        f"| Итого уникальных Item | {s['unique_items']} |", "",
        "## Причины отказов", "",
        *[f"- {k}: {v}" for k, v in reasons.most_common()], "",
        "## Покрытие полей (доля заполненных, %)", "",
        *[f"- {k}: {v}%" for k, v in cov.items()],
        f"- доля IT-вакансий (тег `it`): {it_share}%",
        f"- стажировок (тег `internship`): {n_intern} из {s['unique_items']}, из них IT: {n_intern_it}", "",
        "## Ручная проверка", "",
        "Покрытие — это не точность. Точность извлечения измеряется на ручной выборке из 100 записей: "
        "`sample_for_labeling()` -> разметка 1/0 в колонках `ok_*` -> `evaluate_labels()`.",
    ]
    return "\n".join(lines)


def _salary_str(i) -> str | None:
    if not (i.salary_min or i.salary_max):
        return None
    lo, hi = i.salary_min, i.salary_max
    rng = f"{lo}" if lo == hi else f"{lo or ''}-{hi or ''}"  # «15000», «50000-300000», «от 250000» -> «250000-»
    return f"{rng} {i.currency}/{i.salary_period}" if i.salary_period else f"{rng} {i.currency}"


def sample_for_labeling(res: Result, n: int = 100, seed: int = 42) -> pd.DataFrame:
    rnd = random.Random(seed)
    pick = rnd.sample(res.items, min(n, len(res.items)))
    rows = [{
        "source": i.source, "external_id": i.external_id, "url": i.url,
        "title": i.title, "company": i.company, "city": i.city,
        "salary": _salary_str(i),
        "level": i.level, "work_format": i.work_format, "description": i.description[:300],
        **{f"ok_{f}": "" for f in LABEL_FIELDS},
    } for i in pick]
    return pd.DataFrame(rows)


def _accuracy(df: pd.DataFrame) -> dict[str, float]:
    out = {}
    for f in LABEL_FIELDS:
        col = pd.to_numeric(df[f"ok_{f}"], errors="coerce").dropna()
        out[f] = round(col.mean() * 100, 1) if len(col) else float("nan")
    return out


def evaluate_labels(df: pd.DataFrame, by_source: bool = False) -> dict:
    """Доля верных значений по каждому полю (1 — верно, 0 — ошибка, пусто — не размечено).

    by_source=True: отдельно для telegram и pdf (в PDF поля структурированы, там точность выше — общий процент без разбивки приукрашивает).
    """
    if not by_source:
        return _accuracy(df)
    key = df["source"].astype(str).str.split(":").str[0]
    return {k: {"n": len(g), **_accuracy(g)} for k, g in df.groupby(key)}
