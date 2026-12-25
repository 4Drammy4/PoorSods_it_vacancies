"""Контракт данных: RawItem (выход сборщиков) -> Item (выход обработки)."""
from __future__ import annotations

from datetime import datetime
from typing import Optional, Union

from pydantic import BaseModel, Field, model_validator


class RawItem(BaseModel):
    source: str
    external_id: str
    url: str
    fetched_at: datetime
    published_at: Optional[datetime] = None
    payload: Union[str, dict]


class Item(BaseModel):
    id: Optional[int] = None  # назначает БД
    source: str
    external_id: str
    title: str = Field(min_length=2, max_length=200)
    company: Optional[str] = None
    city: Optional[str] = None
    salary_min: Optional[int] = Field(default=None, gt=0)
    salary_max: Optional[int] = Field(default=None, gt=0)
    currency: Optional[str] = None
    level: Optional[str] = None
    tags: list[str] = Field(default_factory=list)
    description: str = ""
    url: str = Field(min_length=5)
    published_at: Optional[datetime] = None
    hash: str
    # --- расширения контракта (нужно согласовать PR с участниками 1 и 5) ---
    work_format: Optional[str] = None  # remote | office | hybrid
    salary_period: Optional[str] = None  # month | hour | shift | project
    # отпечаток контакта автора, только для дедупликации; не сериализуется и не попадает в CSV/БД
    contact_hash: Optional[str] = Field(default=None, exclude=True)

    @model_validator(mode="after")
    def _check(self) -> "Item":
        if not any(ch.isalpha() for ch in self.title):
            raise ValueError("title: нет букв")
        lo, hi = self.salary_min, self.salary_max
        if lo and hi and lo > hi:
            raise ValueError("salary_min > salary_max")
        if (lo or hi) and not self.currency:
            raise ValueError("salary без currency")
        top = hi or lo
        if top and self.currency == "RUB" and self.salary_period == "month" and not (5_000 <= top <= 3_000_000):
            raise ValueError(f"salary вне диапазона: {top}")
        return self


class Rejected(BaseModel):
    source: str
    external_id: str
    url: str
    stage: str  # split | extract | validate
    reason: str
    raw_text: str = ""
