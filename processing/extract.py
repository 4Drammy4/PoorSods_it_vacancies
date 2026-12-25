"""Извлечение полей из текста вакансии: зарплата, компания, город, уровень, теги."""
from __future__ import annotations

import hashlib
import re
from typing import Optional

from .clean import clean_text, redact_pii, strip_emoji
from .dictionaries import (
    CITIES, COUNTRIES, COUNTRY_FORMS, CURRENCIES, DIRECTIONS, EXPERIENCE_LEVEL, IT_DIRECTIONS,
    GENERIC_TITLES, IT_DESC_RX, IT_DESC_STRICT, IT_TITLE_RX, LEVELS, TECH, TITLE_PREFIXES,
)

NUM = r"\d{1,3}(?:[ \u00a0]\d{3})+|\d+"
MULT = r"(?:\s*(?:т\.\s?р\.?|тыс\.?|к(?![а-яa-z])))?"
MULT_FLAG = re.compile(r"т\.\s?р|тыс|\d\s?к(?![а-яa-z])")


def _int(s: str) -> int:
    return int(re.sub(r"\D", "", s))


def parse_salary(raw: Optional[str], *, freelance: bool = False, default_currency: Optional[str] = "RUB") -> dict:
    """'от 140 000 до 180 000 руб.' -> {min, max, currency, period}. 'договорная' -> всё None."""
    empty = {"salary_min": None, "salary_max": None, "currency": None, "salary_period": None}
    if not raw:
        return empty
    s = re.sub(r"\([^)]*\)", " ", raw.lower().replace("\u00a0", " "))
    if not re.search(r"\d", s):
        return empty
    lo = hi = None
    if m := re.search(rf"от\s*({NUM}){MULT}\s*до\s*({NUM})", s):
        lo, hi = _int(m[1]), _int(m[2])
    elif m := re.search(rf"({NUM}){MULT}\s*[-–—]\s*({NUM})", s):
        lo, hi = _int(m[1]), _int(m[2])
    elif m := re.search(rf"от\s*({NUM})", s):
        lo = _int(m[1])
    elif m := re.search(rf"до\s*({NUM})", s):
        hi = _int(m[1])
    elif m := re.search(rf"({NUM})", s):
        lo = hi = _int(m[1])
    if MULT_FLAG.search(s):  # «10-12 т.р.»
        lo = lo * 1000 if lo and lo < 1000 else lo
        hi = hi * 1000 if hi and hi < 1000 else hi
    elif lo and hi and lo < 1000 and hi >= 10_000 and lo * 1000 <= hi:  # «от 30 до 100 000»
        lo *= 1000
    explicit_rub = re.search(r"руб|₽|т\.\s?р|\dр\b|\d\s?р\.", s)
    currency = next((c for c, rx in CURRENCIES if re.search(rx, s)), "RUB" if explicit_rub else default_currency)
    if currency is None:  # за рубежом без указанной валюты не угадываем
        return empty
    if re.search(r"в час|/\s?час|за час", s):
        period = "hour"
    elif re.search(r"в смену|за смену|/\s?смен", s):
        period = "shift"
    elif re.search(r"проект", s):
        period = "project"
    elif re.search(r"в месяц|/\s?мес", s):
        period = "month"
    else:
        period = "project" if freelance else ("month" if currency == "RUB" else None)  # период у валюты без «в месяц» не угадываем
    return {"salary_min": lo, "salary_max": hi, "currency": currency, "salary_period": period}


def detect_level(title: str, experience: Optional[str] = None) -> Optional[str]:
    t = title.lower()
    for level, rx in LEVELS:
        if re.search(rx, t):
            return level
    if experience:
        e = experience.lower().replace("–", "-")
        for key, lvl in EXPERIENCE_LEVEL.items():
            if key in e:
                return lvl
    return None


def detect_city(text: str) -> Optional[str]:
    t = text.lower()
    for stem, name in CITIES.items():  # границы слова: «оказанием» ≠ Казань
        if re.search(rf"(?<![а-яёa-z]){stem}[а-яё]{{0,3}}(?![а-яё])", t):
            return name
    return None


def detect_country(text: str) -> Optional[str]:
    t = text.lower()
    return next((name for rx, name in COUNTRY_FORMS if re.search(rx, t)), None)


def detect_format(text: str, hashtags: tuple[str, ...] = ()) -> Optional[str]:
    t = text.lower()
    tagged_remote = "удаленная_работа" in hashtags
    remote = tagged_remote or bool(re.search(r"удал[её]нн|remote|дистанц", t))
    office = bool(re.search(r"\bофис(?:е|а|у)?(?![а-яё])", t))  # «офисного здания» — не формат работы
    if re.search(r"гибрид", t) or (remote and office and not tagged_remote):
        return "hybrid"
    return "remote" if remote else "office" if office else None


def detect_tags(title: str, description: str, hashtags: tuple[str, ...] = ()) -> list[str]:
    text = f"{title}\n{description}".lower()
    # направление: сначала по заголовку; описание — только если заголовок ничего не дал (иначе шум)
    title_dirs = {d for d, rx in DIRECTIONS.items() if re.search(rx, title.lower())}
    tags = title_dirs or {d for d, rx in DIRECTIONS.items() if re.search(rx, text)}
    t = title.lower()
    # IT: направление или роль из названия; по описанию — только если название вообще ничего не сказало, и строгим словарём
    d = description.lower()
    generic = t.startswith(("стажировк", "стипенд"))  # «Стажировка в Греции»: роль названа только в тексте
    is_it = (bool(title_dirs & IT_DIRECTIONS) or bool(re.search(IT_TITLE_RX, t))
             or (not title_dirs and (bool(re.search(IT_DESC_STRICT, d)) or (generic and bool(re.search(IT_DESC_RX, d))))))
    if is_it:
        tags.add("it")
    for tech in TECH:
        if re.search(rf"(?<![\w+#.]){re.escape(tech)}(?![\w+#])", text):
            tags.add(tech)
    if "фриланс" in hashtags:
        tags.add("freelance")
    if "стажировка" in hashtags or re.search(r"стаж[её]р|стажировк|intern", title.lower()):
        tags.add("internship")
    if re.search(r"магистр|\bphd\b", text) or "стипенд" in title.lower():
        tags.add("scholarship")
    if not tags & (set(DIRECTIONS) | {"it"}):
        tags.add("other")
    return sorted(tags)


STOP_COMPANY = {"it", "ит", "срочно", "мы", "ищем", "ищу", "нужен", "нужна", "требуется"}


def detect_company(header: str, description: str) -> tuple[Optional[str], str]:
    """Возвращает (компания, заголовок без хвоста «в Company»)."""
    if m := re.match(r"^Стажировка\s+(?:в|во|от|при)\s+(.+?)(?:\s+(?:в|во)\s|\s+\(|\s+\d{4}|$)", header):
        if re.search(r"[A-Za-z]", m[1]):
            return m[1].strip(), header
    if m := re.search(r"\s+в\s+([A-Z][\w\-]+)$", header):
        return m[1], header[: m.start()].strip()
    d = description.strip()
    first = d.split("\n")[0]
    for rx, text in (
        (r'^[«"“]([^»"”\n]{2,40})[»"”]', d),
        (r"(?i:компани[яиюе]|команд[ауе])\s+[«\"“]?([A-ZА-ЯЁ][\w\-.]*)", d),  # «компания КОРЕАНА», «команду Damac»
        (r"(?i:агентств[ао])\s+([A-ZА-ЯЁ][\w\-]+)", d),                      # «агентства Hashdog»
        (r"^([A-ZА-ЯЁ][\w\-]+)\s+(?:—|–|-)\s", d),                            # «Контур — IT-разработчик …»
        (r"^([A-ZА-ЯЁ][\w\-]+)\s+(?:ищет|ищем|приглашает)\b", d),
        (r'[«"“]([A-ZА-ЯЁ][^»"”\n]{2,40})[»"”]', first),                     # «Аруба», "Eva", "MK Green Factory"
    ):
        m = re.search(rx, text)
        if m and m[1].strip().lower() not in STOP_COMPANY:
            return m[1].strip(), header
    if header.lower().startswith(("стажировка", "стипендия")):  # организация названа в тексте латиницей: Rhodes Scholarship, Cullman Center
        if m := re.search(r"\b([A-Z][a-z]+(?: [A-Z][a-z]+)+)\b", d):
            return m[1], header
    return None, header


def _hashtags(lines: list[str]) -> tuple[str, ...]:
    tags: list[str] = []
    for ln in lines:
        if "#" in ln:
            tags += [t.lower() for t in re.findall(r"#(\w+)", ln)]
    return tuple(tags)


def _clean_title(t: str) -> str:
    t = strip_emoji(t).strip(" :.-—–")
    low = t.lower()
    for p in TITLE_PREFIXES:
        if low.startswith(p + " "):
            t = t[len(p) + 1 :]
            break
    t = t.strip()
    if len(t) > 150:  # защита от слишком длинных заголовков (лимит модели — 200)
        t = t[:150].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"
    return t[:1].upper() + t[1:]


def _contact_hash(lines: list[str]) -> Optional[str]:
    """Отпечаток контакта автора: нужен только чтобы не склеивать объявления РАЗНЫХ авторов. Сам контакт не хранится."""
    for l in lines:
        if l.startswith("💬"):
            m = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+|@\w{4,}", l)
            key = m[0].lower() if m else None
            if not key:
                digits = re.sub(r"\D", "", l)
                key = digits if len(digits) >= 10 else None
            if key:
                return hashlib.sha256(key.encode()).hexdigest()[:16]
    return None


ROLE_WORDS = r"(?:Manager|Developer|Engineer|Specialist|Director|Designer|Analyst|Assistant|Consultant|Administrator|Lead|Officer|Coordinator)"


def _title_from_description(desc: str) -> Optional[str]:
    desc = desc.replace("D.O.O.", "DOO")
    lines = [l.strip() for l in desc.split("\n") if l.strip()]
    if not lines:
        return None
    bullets = [re.sub(r"^[-—•]\s*", "", l) for l in lines if re.match(r"^[-—•]\s*\S", l)]
    if re.match(r"(?i)открыты вакансии", lines[0]) and bullets:
        return ", ".join(bullets[:3])
    if m := re.search(rf"\b((?:[A-Z][a-z]+ )+{ROLE_WORDS})\b", lines[0]):
        return m[1]
    first = re.split(r"[.!?](?:\s|$)", lines[0])[0]
    first = re.sub(r"(?i)^(?:в|на)\s+.+?\s+(?:требуется|требуются|ищем)\s+", "", first)  # «В салон красоты требуются …»
    first = re.sub(r"(?i)^(?:срочно\s+)?(?:ищем|ищу|требуется|требуются|нужен|нужна|нужны)\s+", "", first).strip(" ,;:")
    if len(first) > 70:
        first = first[:70].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"
    return first or None


def split_digest(text: str) -> list[tuple[str, str]]:
    """Подборка «Подобрали для вас актуальные стажировки»: заголовок, затем пары (название, описание)."""
    chunks = [c.strip() for c in re.split(r"\n\s*\n", text) if c.strip()]
    body = [c for c in chunks if "Подобрали для вас" not in c and "#" not in c and "⬅" not in c and not c.startswith("⚽")]
    if len(body) < 2 or len(body) % 2:
        return []
    return [(strip_emoji(body[i]).strip(), clean_text(body[i + 1])) for i in range(0, len(body), 2)]


def parse_telegram_block(block: str) -> Optional[dict]:
    """Один блок (одна вакансия) из поста канала. None — это не вакансия."""
    lines = [ln.strip() for ln in block.strip().split("\n")]
    flat = "\n".join(lines)
    hashtags = _hashtags(lines)
    pay_line = next((strip_emoji(l) for l in lines if re.match(r"^\W*Оплата\b", strip_emoji(l))), None)
    if pay_line is None:  # «Оклад 8500 лир», «зп 900 евро»: берём только текст после ключевого слова
        for l in lines:
            if m := re.search(r"(?i)(?:оклад|\bз/?п\b|зарплат\w*|оплачивается)(.*)", strip_emoji(l)):
                pay_line = m[1]
                break
    if not hashtags and pay_line is None and "💬" not in flat:
        return None

    body = [l for l in lines if l and not l.startswith(("💼", "💬")) and not re.match(r"^\W*(Оплата|Пишите|Звоните)\b", strip_emoji(l))]
    if not body:
        return None
    header = strip_emoji(body[0]).strip()
    rest = body[1:]
    city = None
    country_fb = None
    foreign = header.lower() in COUNTRIES
    if foreign:  # «📍 Грузия 🇬🇪 / г. Батуми»
        country = header
        if rest and re.match(r"^г\.\s*", rest[0]):
            city = re.sub(r"\s*-\s*", "-", re.sub(r"^г\.\s*", "", rest[0]).strip())
            city = re.sub(r"(?i)\s+и\s+окрестност\w*$", "", city)
            rest = rest[1:]
        job_tags = [t for t in hashtags if t not in COUNTRIES and t.replace("_", " ") != country.lower()]
        header = job_tags[-1].replace("_", " ") if job_tags else "Вакансия"
        country_fb = country
    description = clean_text("\n".join(rest))
    if foreign and header.lower() in GENERIC_TITLES:
        header = _title_from_description(description) or header
    company, header = detect_company(header, description)
    title = _clean_title(header)
    salary = parse_salary(pay_line, freelance="фриланс" in hashtags, default_currency=None if foreign else "RUB")
    description = redact_pii(description)
    return {
        "title": title,
        "company": company,
        "city": city or detect_city(f"{title}\n{description}") or detect_country(title) or country_fb,
        "level": detect_level(title),
        "work_format": detect_format(f"{title}\n{description}", hashtags),
        "tags": detect_tags(title, description, hashtags),
        "description": description,
        "contact_hash": _contact_hash(lines),
        **salary,
    }


def parse_pdf_block(block: str) -> Optional[dict]:
    """Блок вакансии из vacancies.pdf: заголовок + «Город/Зарплата/Опыт/Формат» + описание."""
    lines = [l.strip() for l in block.strip().split("\n") if l.strip()]
    if len(lines) < 2:
        return None
    fields: dict[str, str] = {}
    desc: list[str] = []
    for ln in lines[1:]:
        m = re.match(r"^(Город|Зарплата|Опыт|Формат):\s*(.*)$", ln)
        if m and not desc:
            fields[m[1]] = m[2]
        else:
            desc.append(ln)
    if "Город" not in fields:
        return None
    title = lines[0]
    description = clean_text(" ".join(desc))
    fmt = {"удаленно": "remote", "офис": "office", "гибрид": "hybrid"}.get(fields.get("Формат", "").lower())
    return {
        "title": title,
        "company": None,
        "city": fields["Город"],
        "level": detect_level(title, fields.get("Опыт")),
        "work_format": fmt,
        "tags": detect_tags(title, description),
        "description": description,
        **parse_salary(fields.get("Зарплата")),
    }
