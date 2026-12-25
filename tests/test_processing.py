from datetime import datetime, timezone

import pytest

from processing.extract import detect_level, parse_salary
from processing.loaders import split_vacancies
from processing.models import RawItem
from processing.pipeline import process

NOW = datetime(2026, 12, 11, tzinfo=timezone.utc)
SEP = "\n\n➕➕➕➕➕➕➕➕➕➕➕\n\n"
FOOTER = "⚽️ Разработать контент-план ⬅️"
BOT = "http://t.me/freepeople_bot?start=kanal"


def tg(ext_id, text, links=(BOT,)):
    return RawItem(source="telegram:freetasks", external_id=str(ext_id), url=f"https://t.me/freetasks/{ext_id}",
                   fetched_at=NOW, published_at=NOW, payload={"text": text, "links": list(links)})


@pytest.mark.parametrize("raw,lo,hi,cur,period", [
    ("Оплата: от 140 000 до 180 000 руб. до вычета налогов.", 140000, 180000, "RUB", "month"),
    ("Оплата: от 50 600 руб. до вычета налогов.", 50600, None, "RUB", "month"),
    ("Оплата:  40 000 руб.", 40000, 40000, "RUB", "month"),
    ("Оплата: от 30 до 100 000 руб. на руки.", 30000, 100000, "RUB", "month"),
    ("Оплата: 10-12 т.р.", 10000, 12000, "RUB", "month"),
    ("Оплата: от 10 т.р. в месяц", 10000, None, "RUB", "month"),
    ("Оплата: 25000р", 25000, 25000, "RUB", "month"),
    ("Оплата: 12 € в час на старте", 12, 12, "EUR", "hour"),
    ("Зарплата: 240 000 - 300 000 руб.", 240000, 300000, "RUB", "month"),
    ("Стажировка оплачивается от 2000 AED в месяц.", 2000, None, "AED", "month"),
])
def test_salary(raw, lo, hi, cur, period):
    r = parse_salary(raw)
    assert (r["salary_min"], r["salary_max"], r["currency"], r["salary_period"]) == (lo, hi, cur, period)


def test_salary_negotiable_is_none():
    assert parse_salary("Оплата: договорная")["salary_min"] is None
    assert parse_salary("Оплата: фикс + % с запуска")["salary_min"] is None


def test_salary_ignores_parenthesis_and_freelance_default():
    assert parse_salary("З/П на испытательном сроке (3 месяца) - 900 евро")["salary_min"] == 900
    assert parse_salary("Оплата: 1 500 руб.", freelance=True)["salary_period"] == "project"


def test_level():
    assert detect_level("Стажер-разработчик C# / .NET") == "стажёр"
    assert detect_level("Team Lead Backend (Go)") == "lead"
    assert detect_level("Python Backend", "3-6 лет") == "senior"
    assert detect_level("Junior Data Analyst", "Без опыта") == "junior"


def test_composite_post_split_and_footer_removed():
    text = (f"🎨 Дизайнер карточек товара\n\nНужна инфографика.\n\n🍬 Оплата: договорная\n\n💬 Пишите: @example_user1\n\n💼 #дизайнер #фриланс"
            f"{SEP}📄 Таргетолог\n\nИщем таргетолога. Опыт от 2 лет.\n\n🍬 Оплата:  40 000 руб.\n\n💬 Пишите: @example_user2\n\n💼 #таргетолог #фриланс"
            f"{SEP}{FOOTER}")
    res = process([tg(17, text)])
    assert [i.title for i in res.items] == ["Дизайнер карточек товара", "Таргетолог"]
    assert [i.external_id for i in res.items] == ["17.1", "17.2"]
    assert res.items[1].salary_min == 40000
    assert res.items[0].salary_min is None
    assert not res.rejected


def test_pii_is_redacted():
    text = ("💻 Разработчик 1С\n\nКомпания КОРЕАНА уже 20 лет продаёт запчасти.\n\n🍬 Оплата: от 140 000 до 180 000 руб.\n\n"
            "💬 Звоните: +7 (921) 4084575 или @someone_hr, a@b.ru\n\n💼 #разработчик #удаленная_работа")
    it = process([tg(35, text, links=["https://t.me/freetasks_robot"])]).items[0]
    assert it.company == "КОРЕАНА"
    assert it.work_format == "remote"
    assert "1c" in it.tags or "1с" in it.tags
    assert "4084575" not in it.description and "someone_hr" not in it.description


def test_country_header_post():
    text = ("📍 Грузия 🇬🇪\nг. Батуми\n\nИщем повара-универсала на график 2/2, зарплата 80 лари в смену\n\n"
            "💬 Пишите: @irina\n\n💼 #грузия #повар")
    it = process([tg(69, text)]).items[0]
    assert (it.title, it.city) == ("Повар", "Батуми")
    assert (it.salary_min, it.currency, it.salary_period) == (80, "GEL", "shift")  # «2/2» не путаем с суммой


def test_internship_company_and_link():
    text = "📍 Стажировка в UN Development Programme\n\nНужен человек для SMM.\n\n💬 Подать заявку: Клик\n\n💼 #стажировка"
    it = process([tg(30, text, links=[BOT, "https://jobs.undp.org/x"])]).items[0]
    assert it.company == "UN Development Programme"
    assert it.level == "стажёр"
    assert it.url == "https://jobs.undp.org/x"


def test_promo_post_goes_to_rejected():
    promo = "⏺Как быстро решать задачи заказчика?\n\nFree People — сервис заказа услуг.\n\nРешаем задачи 24/7: @freepeople_bot"
    res = process([tg(33, promo)])
    assert not res.items and res.rejected[0].external_id == "33"
    assert "not_vacancy" in res.rejected[0].reason


DIGEST = ("📍 Подобрали для вас актуальные стажировки:\n\n🇨🇴 Стажировка в Колумбии\n\nСтипендии для отличников.\n\n"
          "🇰🇷 Стажировка в Южной Корее\n\nСтипендиальная программа для студентов.\n\n"
          "🇦🇪 Стажировка в Fendi в Дубае\n\nМерчендайзер в розничной сети.\n\n💼 #стажировка #колумбия #корея")


def test_digest_is_split_into_internships_with_links():
    links = [BOT, "https://a.example/colombia", "https://b.example/korea", "https://c.example/fendi"]
    res = process([tg(219, DIGEST + SEP + FOOTER, links=links)])
    assert not res.rejected
    assert [i.external_id for i in res.items] == ["219.1", "219.2", "219.3"]
    assert [i.title for i in res.items][2] == "Стажировка в Fendi в Дубае"
    assert res.items[2].company == "Fendi"
    assert all("internship" in i.tags for i in res.items)
    assert [i.url for i in res.items] == links[1:]


def test_digest_links_not_mapped_when_count_differs():
    links = [BOT, "https://a.example/1", "https://b.example/2"]  # 2 ссылки на 3 записи — порядок не гарантирован
    res = process([tg(231, DIGEST, links=links)])
    assert {i.url for i in res.items} == {"https://t.me/freetasks/231"}


def test_repeated_digest_collapses():
    links = [BOT, "https://a.example/colombia", "https://b.example/korea", "https://c.example/fendi"]
    res = process([tg(219, DIGEST, links=links), tg(250, DIGEST, links=links)])
    assert len(res.items) == 3 and len(res.duplicates) == 3


def test_different_apply_links_are_not_duplicates():
    """Реальный случай: два набора в UNDP (SMM и контент) с похожим текстом и разными ссылками."""
    mk = lambda i, what, link: tg(i, f"📍 Стажировка в UN Development Programme\n\nНужен человек, который будет заниматься {what}. "
                                     "Ищут студентов или недавних выпускников релевантных специальностей, которые свободно говорят на английском.\n\n"
                                     "💬 Подать заявку: Клик\n\n💼 #стажировка", links=[BOT, link])
    res = process([mk(30, "SMM организации", "https://jobs.undp.org/1"), mk(127, "созданием контента и ведением коммуникаций", "https://bit.ly/2")])
    assert len(res.items) == 2 and not res.duplicates
    # без разных ссылок те же два текста склеились бы нечётким дублем
    res2 = process([mk(30, "SMM организации", "https://x.org/1"), mk(127, "созданием контента и ведением коммуникаций", "https://x.org/1")])
    assert len(res2.items) == 1


def test_different_authors_are_not_duplicates_but_same_author_is():
    mk = lambda i, who: tg(i, f"📄 SEO-специалист\n\nНужен SEO-специалист для раскрутки сайта про чай.\n\n🍬 Оплата: договорная\n\n💬 Пишите: @{who}\n\n💼 #seo #фриланс")
    res = process([mk(1, "author_one"), mk(2, "author_two"), mk(3, "author_one")])
    assert len(res.items) == 2 and len(res.duplicates) == 1
    assert "author_one" not in str(res.items[0].model_dump())  # контакт нигде не светится


def test_foreign_salary_without_currency_is_dropped():
    text = "📍 Индия 🇮🇳\n\nИщу поваров. Нужны люди только с опытом. ЗП от 1000до 2500 в смену.\n\n💬 Пишите: @example_user3\n\n💼 #индия #повар"
    it = process([tg(271, text)]).items[0]
    assert it.salary_min is None and it.currency is None


def test_generic_hashtag_title_comes_from_text():
    text = ("📍 ОАЭ 🇦🇪\n\nВ нашу direct команду Damac требуется Relationship Manager. Опыт в продажах обязателен.\n\n"
            "💬 Пишите: @someone1\n\n💼 #оаэ #строительство")
    assert process([tg(242, text)]).items[0].title == "Relationship Manager"
    text2 = "📍 ОАЭ 🇦🇪\n\nОткрыты вакансии:\n- Мастер маникюра\n- Стилист\n- Мастер по ресницам\n\n💬 Пишите: @someone2\n\n💼 #оаэ #бьюти"
    assert process([tg(207, text2)]).items[0].title == "Мастер маникюра, Стилист, Мастер по ресницам"


def test_office_building_is_not_work_format():
    from processing.extract import detect_format
    assert detect_format("Рецепционист для офисного здания") is None
    assert detect_format("Работа в офисе на Рокоссовского") == "office"


def test_experience_over_six_is_senior_not_lead():
    assert detect_level("DevSecOps Engineer", "Более 6 лет") == "senior"
    assert detect_level("Team Lead Backend (Go)", "Более 6 лет") == "lead"


def test_validation_rejects_bad_salary():
    text = "💻 Программист\n\nНужен программист.\n\n🍬 Оплата: от 500 руб.\n\n💬 Пишите: @abcde\n\n💼 #программист"
    res = process([tg(1, text)])
    assert not res.items and res.rejected[0].stage == "validate"
    assert "salary" in res.rejected[0].reason


def test_exact_and_fuzzy_dedup():
    a = ("📍 Турция 🇹🇷\n\n\"Junior Cafe\" (Махмутлар) ищет сотрудника в игровую на полный рабочий день. График с 09:00 до 22:00.\n\n"
         "💬 Пишите: @magnatt81\n\n💼 #турция #игровая")
    b = a.replace("рабочий день.", "рабочий день.") .replace("График с", "График работы с") + ""
    b = b.replace("💬", "Деньги раз в две недели.\n\n💬")
    other = "📍 Турция 🇹🇷\n\nИщем кальянного мастера с опытом от года в кальянную.\n\n💬 Пишите: @x1234\n\n💼 #турция #кальянщик"
    res = process([tg(165, a), tg(242, b), tg(300, a), tg(301, other)])
    assert len(res.items) == 2
    assert sorted(d["kind"] for d in res.duplicates) == ["exact", "fuzzy"]


def test_different_freelancers_not_merged():
    mk = lambda i, who, what: tg(i, f"📄 SEO-специалист\n\n{what}\n\n🍬 Оплата: договорная\n\n💬 Пишите: @{who}\n\n💼 #seo #фриланс")
    res = process([mk(1, "aaaaa", "Нужен SEO для сайта про чай."), mk(2, "bbbbb", "Продвинуть интернет-магазин PlayStation в топ.")])
    assert len(res.items) == 2


PDF_TEXT = """Python Backend Developer (Middle/Senior)
Город: Москва
Зарплата: 240 000 - 300 000 руб.
Опыт: 3-6 лет
Формат: Удаленно
Стек: Python 3.11, FastAPI, PostgreSQL, Redis, Docker, Kafka. Разработка
высоконагруженных микросервисов для финтех-платформы.
Junior Data Analyst
Город: Екатеринбург
Зарплата: 85 000 руб.
Опыт: Без опыта
Формат: Офис
Обучим SQL, Python (Pandas) и BI-системам.
\x0cTeam Lead Backend (Go)
Город: Москва
Зарплата: от 420 000 руб.
Опыт: Более 6 лет
Формат: Удаленно
Руководство командой, Golang, gRPC и ClickHouse.
"""


def test_pdf_vacancies():
    blocks = split_vacancies(PDF_TEXT)
    assert len(blocks) == 3
    raws = [RawItem(source="pdf:vacancies", external_id=str(i), url=f"file://v.pdf#{i}", fetched_at=NOW, payload=b)
            for i, b in enumerate(blocks, 1)]
    items = {i.title: i for i in process(raws).items}
    be = items["Python Backend Developer (Middle/Senior)"]
    assert (be.city, be.salary_min, be.salary_max, be.work_format, be.level) == ("Москва", 240000, 300000, "remote", "middle")
    assert {"backend", "python", "fastapi", "postgresql", "docker", "it"} <= set(be.tags)
    da = items["Junior Data Analyst"]
    assert (da.level, da.work_format, da.salary_min) == ("junior", "office", 85000)
    assert items["Team Lead Backend (Go)"].level == "lead"
    assert items["Team Lead Backend (Go)"].salary_max is None


def test_real_sample_regressions():
    """Регрессии, найденные на реальных постах telegram_raw_initial.jsonl."""
    from processing.loaders import load_jsonl
    res = process(load_jsonl("data/sample_real.jsonl"))
    by_id = {i.external_id: i for i in res.items}
    assert by_id["35"].city is None            # «оказанием» не должно давать «Казань»
    assert "sales" not in by_id["35"].tags     # «продажей запчастей» — не направление вакансии
    assert by_id["168"].work_format == "remote"
    assert by_id["69.2"].city == "Абу-Даби"
    assert "242" not in by_id and "165" in by_id   # репост Junior Cafe (тот же автор) схлопнут нечётким дублем
    assert [d["kind"] for d in res.duplicates].count("fuzzy") == 1
    assert {r.external_id for r in res.rejected} == {"33"}            # реклама; подборка 219 разобрана на стажировки
    assert {"219.1", "219.2"} <= set(by_id) and "internship" in by_id["219.1"].tags


def test_real_posts_from_review():
    """Случаи, найденные при просмотре duplicates.csv / labeling_sample.csv."""
    from processing.loaders import load_jsonl
    res = process(load_jsonl("data/sample_real.jsonl"))
    by_id = {i.external_id: i for i in res.items}
    assert "30" in by_id and "127" in by_id                      # два разных набора UNDP остались оба
    assert "101.2" in by_id and "196.2" in by_id                 # SEO-специалисты разных авторов — не дубли
    assert {"231.1", "231.2", "231.3"} <= set(by_id) and not any(k.startswith("262") for k in by_id)
    assert "scholarship" in by_id["231.1"].tags and "internship" in by_id["231.2"].tags
    assert "support" not in by_id["219.2"].tags
    assert by_id["271.1"].title == "Мастера по волосам, маникюру, лэшмейкеры"
    assert by_id["271.2"].salary_min is None                     # валюта за рубежом не угадывается
    assert by_id["207.1"].title.startswith("Мастер маникюра")


def _post(i, title, body, tags="#фриланс"):
    return tg(i, f"📄 {title}\n\n{body}\n\n🍬 Оплата: договорная\n\n💬 Пишите: @author{i}x\n\n💼 {tags}")


def test_it_only_filter():
    raws = [
        _post(1, "Программист", "Нужен программист для создания сайта"),
        _post(2, "Разработчик 1С", "Нужен 1С разработчик для доработки конфигурации", "#разработчик"),
        _post(3, "Бухгалтер 1С", "Нужен бухгалтер для ведения учёта в 1С", "#бухгалтер"),
        _post(4, "Таргетолог", "Нужен таргетолог для рекламы"),
        _post(5, "Менеджер по продажам", "Продажи в IT-компании, работа с клиентами", "#менеджер"),
        _post(6, "Дизайнер", "Нужен дизайнер логотипа"),
    ]
    res = process(raws, it_only=True)
    assert [i.title for i in res.items] == ["Программист", "Разработчик 1С"]
    assert {r.external_id for r in res.filtered} == {"3", "4", "5", "6"}
    assert res.stats["not_it"] == 4 and not res.rejected
    assert len(process(raws).items) == 6  # без флага ничего не отфильтровывается


def test_it_internship_with_generic_title_is_kept():
    it = ("📍 Стажировка в Великобритании\n\nСтажировка для иностранных студентов в качестве UI/UX - разработчика. "
          "Стажер будет создавать веб-сайты.\n\n💬 Подать заявку: Клик\n\n💼 #стажировка #великобритания")
    mkt = ("📍 Стажировка в L’Oreal во Франции\n\nИсследования и аналитику контента в Google Trends и LinkedIn.\n\n"
           "💬 Подать заявку: Клик\n\n💼 #стажировка #франция")
    res = process([tg(160, it), tg(97, mkt)], it_only=True)
    assert [i.external_id for i in res.items] == ["160"] and {r.external_id for r in res.filtered} == {"97"}


def test_pdf_it_roles():
    from processing.extract import parse_pdf_block
    for title in ["Database Administrator (PostgreSQL)", "Product Manager (IT)", "UX/UI Дизайнер", "Технический писатель", "IT-рекрутер", "Администратор 1С"]:
        d = parse_pdf_block(f"{title}\nГород: Москва\nЗарплата: 100 000 руб.\nОпыт: 1-3 года\nФормат: Офис\nОписание.")
        assert "it" in d["tags"], title


def test_evaluate_labels_by_source():
    import pandas as pd
    from processing.quality import LABEL_FIELDS, evaluate_labels
    rows = [{"source": "telegram:x", **{f"ok_{f}": v for f in LABEL_FIELDS}} for v in (1, 0)]
    rows += [{"source": "pdf:v", **{f"ok_{f}": 1 for f in LABEL_FIELDS}}]
    df = pd.DataFrame(rows)
    assert evaluate_labels(df)["title"] == 66.7
    r = evaluate_labels(df, by_source=True)
    assert r["telegram"]["title"] == 50.0 and r["pdf"]["title"] == 100.0 and r["telegram"]["n"] == 2


def test_employer_words_in_description_do_not_make_it():
    text = ("🆔 Специалист по тендерам\n\nКоманда IT разработчиков запустили проект «Onado», который обеспечит вас доходом от поиска информации.\n\n"
            "🍬 Оплата: от 50 000 до 300 000 руб. на руки.\n\n💬 Пишите: @someone9\n\n💼 #специалист #удаленная_работа")
    assert not process([tg(60, text)], it_only=True).items
    lineage = ("💻 Серверы Lineage 2: создание и сопровождение\n\nТребуется человек с опытом серверов по игре.\n— Знание языков Java, SQL, Html\n\n"
               "🍬 Оплата: от 30 до 100 000 руб.\n\n💬 Пишите: @someone8\n\n💼 #программист #удаленная_работа")
    assert process([tg(49, lineage)], it_only=True).items


def test_salary_string_in_labeling_sample():
    from processing.quality import sample_for_labeling
    text = "💻 Программист\n\nНужен программист для лэндинга.\n\n🍬 Оплата: 15000 р.\n\n💬 Пишите: @someone7\n\n💼 #программист #фриланс"
    df = sample_for_labeling(process([tg(120, text)]))
    assert df.loc[0, "salary"] == "15000 RUB/project"


def _one(text):
    r = process([tg(1, text)])
    assert not r.rejected
    return (r.items + r.filtered)[0]


def test_review_foreign_company_city_salary():
    it = _one('📍 Черногория 🇲🇪\n\nВ Компанию ландшафтного строительства D.O.O. "MK Green Factory" требуются работники. '
              'З/П на испытательном сроке (3 месяца) - 900 евро.\n\n💬 Пишите: @x\n\n💼 #черногория #работники')
    assert it.company == "MK Green Factory" and it.title == "Работники" and it.city == "Черногория"
    assert (it.salary_min, it.currency, it.salary_period) == (900, "EUR", None)


def test_review_specific_city_beats_country():
    it = _one("📍 Израиль 🇮🇱\n\nВ Нетанию на уборку в торговый центр требуется работница\n\n💬 Пишите: @x\n\n💼 #израиль #уборка")
    assert it.city == "Нетания" and it.company is None


def test_review_urgent_is_not_company_and_title_not_cut_mid_word():
    it = _one("📍 Израиль 🇮🇱\n\nСрочно ищем женщину на кондиционерскую фабрику в Ришон Ле Цион! Подходит всем.\n\n"
              "🍬 Оплата: 40 шекелей\n\n💬 Пишите: @x\n\n💼 #израиль #кондиционеры")
    assert it.company is None and it.city == "Ришон-Ле-Цион"
    assert it.salary_period is None and not it.title.lower().startswith("срочно")


def test_review_internship_country_in_title_is_city():
    for title, city in [("Стажировка в Греции", "Греция"), ("Стажировка в Fendi в Дубае", "Дубай")]:
        it = _one(f"📍 {title}\n\nОписание стажировки для студентов.\n\n💬 Подать заявку: Клик\n\n💼 #стажировка")
        assert it.city == city


def test_long_title_is_truncated_not_rejected():
    it = _one("📍 " + "слово " * 60 + "\n\nОписание\n\n💬 Пишите: @x\n\n💼 #работа")
    assert len(it.title) <= 151


def test_it_is_not_a_company_and_suburbs_stripped():
    it = _one("📍 Россия\n\nКоманда IT разработчиков запустили проект, ищем специалиста по тендерам.\n\n💬 Пишите: @x\n\n💼 #тендеры")
    assert it.company is None
    it = _one("📍 Германия 🇩🇪\nг. Нюрнберг и окрестности\n\nТребуется человек на гипсокартон.\n\n💬 Пишите: @x\n\n💼 #работа")
    assert it.city == "Нюрнберг"
