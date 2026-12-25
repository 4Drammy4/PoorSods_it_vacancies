"""Загрузка образцов выгрузок (пока сборщики не готовы): jsonl Telegram и vacancies.pdf."""
from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from .models import RawItem


def load_jsonl(path: str | Path) -> list[RawItem]:
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                out.append(RawItem.model_validate(json.loads(line)))
    return out


def pdf_text(path: str | Path) -> str:
    """pdftotext, если установлен; иначе pypdf (чисто питоновский, работает на Windows)."""
    try:
        return subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(path), "-"],
                              capture_output=True, text=True, check=True).stdout
    except (FileNotFoundError, subprocess.CalledProcessError):
        from pypdf import PdfReader
        return "\n".join((page.extract_text() or "") for page in PdfReader(str(path)).pages)


def split_vacancies(text: str) -> list[str]:
    """Заголовок вакансии = строка, за которой идёт «Город: …»."""
    lines = [l.strip() for l in text.replace("\x0c", "\n").split("\n")]
    lines = [l for l in lines if l]
    starts = [i for i in range(len(lines) - 1) if lines[i + 1].startswith("Город:") and not lines[i].startswith(("Город", "Зарплата", "Опыт", "Формат"))]
    return ["\n".join(lines[a:b]) for a, b in zip(starts, starts[1:] + [len(lines)])]


def load_vacancies_pdf(path: str | Path, *, text: str | None = None) -> list[RawItem]:
    now = datetime.now(timezone.utc)
    name = Path(path).stem
    return [
        RawItem(source=f"pdf:{name}", external_id=str(i), url=f"file://{Path(path).name}#{i}",
                fetched_at=now, payload=block)
        for i, block in enumerate(split_vacancies(text if text is not None else pdf_text(path)), 1)
    ]
