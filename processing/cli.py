"""python -m processing.cli --jsonl data/telegram_raw_initial.jsonl --pdf data/vacancies.pdf --out out/"""
from __future__ import annotations

import argparse
from pathlib import Path

from .loaders import load_jsonl, load_vacancies_pdf
from .pipeline import process
from .quality import items_df, report_md, sample_for_labeling

import pandas as pd


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jsonl", nargs="*", default=[])
    ap.add_argument("--pdf", nargs="*", default=[])
    ap.add_argument("--out", default="out")
    ap.add_argument("--include-non-it", action="store_true", help="не отфильтровывать не-IT вакансии")
    ap.add_argument("--telegram-sample", type=int, default=0, metavar="N", help="выборка N постов Telegram (включая не-IT) для разметки: labeling_sample_telegram.csv")
    a = ap.parse_args()
    raws = [r for p in a.jsonl for r in load_jsonl(p)] + [r for p in a.pdf for r in load_vacancies_pdf(p)]
    res = process(raws, it_only=not a.include_non_it)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    items_df(res).to_csv(out / "items.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame([r.model_dump() for r in res.rejected]).to_csv(out / "rejected.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(res.duplicates, columns=["hash", "duplicate_of", "kind", "score", "source", "external_id", "title", "kept_external_id"]).to_csv(out / "duplicates.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame([r.model_dump() for r in res.filtered], columns=["source", "external_id", "url", "stage", "reason", "raw_text"]).to_csv(
        out / "filtered_not_it.csv", index=False, encoding="utf-8-sig")
    if a.telegram_sample:  # логика извлечения одна для IT и не-IT, поэтому точность проще мерить на всех постах канала
        from .pipeline import Result
        all_res = process(raws, it_only=False)
        tg = Result(items=[i for i in all_res.items if i.source.startswith("telegram:")])
        sample_for_labeling(tg, n=a.telegram_sample).to_csv(out / "labeling_sample_telegram.csv", index=False, encoding="utf-8-sig")
    sample_for_labeling(res).to_csv(out / "labeling_sample.csv", index=False, encoding="utf-8-sig")
    (out / "quality_report.md").write_text(report_md(res), encoding="utf-8")
    print(res.stats)


if __name__ == "__main__":
    main()
