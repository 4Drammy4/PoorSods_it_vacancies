"""Словари для извлечения полей. Расширяются без правки логики."""

COUNTRIES = {
    "грузия", "оаэ", "турция", "черногория", "германия", "китай", "израиль", "кипр",
    "индия", "вьетнам", "корея", "франция", "сша", "польша", "чехия", "италия", "испания",
}

CITIES = {  # основа -> каноническое название
    "москв": "Москва", "санкт-петербург": "Санкт-Петербург", "петербург": "Санкт-Петербург",
    "екатеринбург": "Екатеринбург", "новосибирск": "Новосибирск", "казан": "Казань",
    "нижн\\w+ новгород": "Нижний Новгород", "краснодар": "Краснодар", "самар": "Самара",
    "волгоград": "Волгоград", "минск": "Минск", "алматы": "Алматы", "тбилиси": "Тбилиси",
    "нижневартовск": "Нижневартовск", "ростов": "Ростов-на-Дону", "уфа": "Уфа",
    # города из зарубежных вакансий
    "нетани": "Нетания", "ришон": "Ришон-Ле-Цион", "тель-авив": "Тель-Авив", "батуми": "Батуми",
    "дуба(?:е|й)": "Дубай", "абу.?даби": "Абу-Даби", "лимасол": "Лимасол", "нюрнберг": "Нюрнберг",
    "телави": "Телави", "шипк": "Шипка", "стамбул": "Стамбул", "махмутлар": "Махмутлар",
}

# страна по названию («Стажировка в Греции») — для поля city, когда города нет
COUNTRY_FORMS = [
    (r"гре[цч]и", "Греция"), (r"колумби", "Колумбия"), (r"южной коре", "Южная Корея"), (r"\bсша\b", "США"),
    (r"великобритани", "Великобритания"), (r"болгари", "Болгария"), (r"германи", "Германия"),
    (r"франци", "Франция"), (r"\bдании\b", "Дания"), (r"итали", "Италия"), (r"финлянди", "Финляндия"),
    (r"чехи", "Чехия"), (r"израил", "Израиль"), (r"\bоаэ\b", "ОАЭ"), (r"турци", "Турция"),
    (r"кипр", "Кипр"), (r"грузи", "Грузия"), (r"черногори", "Черногория"), (r"испани", "Испания"),
]

# направление -> регулярка по title+description (нижний регистр)
DIRECTIONS = {
    "backend": r"backend|бэкенд|django|fastapi|spring|golang|\(go\)|laravel|ruby|asp\.net|nestjs|\.net|\bnet\b|\bphp\b|\bjava\b",
    "frontend": r"frontend|фронтенд|react|vue|angular|верстк",
    "mobile": r"\bios\b|android|flutter|kotlin|swift|мобильн",
    "data": r"data (analyst|engineer|scientist)|аналитик|\betl\b|airflow|\bbi\b|power bi",
    "ml": r"\bml\b|machine learning|pytorch|catboost|компьютерн\w+ зрени|mlops|нейросет",
    "devops": r"devops|kubernetes|ci/cd|terraform|ansible|системный администратор|сетев\w+ инженер|sysadmin",
    "qa": r"\bqa\b|тестировщик|тестирован|автотест",
    "security": r"безопасност|appsec|devsecops",
    "design": r"дизайн|ux/ui|figma|\bux\b",
    "management": r"product manager|project manager|scrum|тимлид|team ?lead|руководител|\bcto\b|архитектор",
    "1c": r"1[сc]\b",
    "marketing": r"\bsmm\b|\bseo\b|таргет|маркетолог|копирайтер|контент|сторис|арбитраж",
    "sales": r"продаж|менеджер по",
    "support": r"техническ\w+ поддержк|\bsupport\b|консультант",
    "hr": r"рекрутер|\bhr\b|подбор персонала",
}
IT_DIRECTIONS = {"backend", "frontend", "mobile", "data", "ml", "devops", "qa", "security"}  # «1c» не входит: бухгалтер 1С — не IT

TECH = [
    "python", "django", "fastapi", "flask", "java", "kotlin", "swift", "golang", "rust", "c++", "c#",
    ".net", "php", "laravel", "ruby", "react", "vue", "angular", "typescript", "node.js", "postgresql",
    "mysql", "clickhouse", "redis", "kafka", "rabbitmq", "docker", "kubernetes", "terraform", "ansible",
    "airflow", "spark", "pytorch", "sql", "pandas", "power bi", "figma", "selenium", "pytest",
    "playwright", "unity", "flutter", "dart", "jira",
]

LEVELS = [  # от младшего к старшему: для «Middle/Senior» берём нижнюю границу (полезнее студенту)
    ("стажёр", r"стаж|intern|trainee"),
    ("junior", r"junior|джун|младш"),
    ("middle", r"middle|мидл"),
    ("senior", r"senior|сеньор|ведущ"),
    ("lead", r"team ?lead|тимлид|\blead\b|руководител|\bhead\b|\bcto\b"),
]
EXPERIENCE_LEVEL = {"без опыта": "junior", "1-3": "middle", "3-6": "senior", "более 6": "senior"}  # lead определяем только по названию

CURRENCIES = [
    ("EUR", r"€|евро|\beur\b"), ("USD", r"\$|usd|долл"), ("GBP", r"£"),
    ("GEL", r"лар[иь]|\bgel\b"), ("AED", r"aed|дирхам"), ("TRY", r"лир"), ("ILS", r"шек|₪"),
]

BOT_LINK_MARKERS = ("freepeople_bot", "freetasks_robot")
TITLE_PREFIXES = ("разыскивается", "требуется", "ищем", "ищу", "нужен", "нужна")

# хэштег-«профессия» в постах про заграницу бывает не должностью, а отраслью — тогда берём название из текста
GENERIC_TITLES = {"вакансии", "бьюти", "красота", "строительство", "танцы", "съемочная", "фабрика", "уборка", "кондиционеры"}

# IT-роль по названию вакансии (нижний регистр)
IT_TITLE_RX = (r"разработчик|программист|developer|engineer|инженер|devops|devsecops|mlops|\bqa\b|тестировщик|аналитик|analyst|"
               r"архитектор|scrum|product manager|project manager|продакт|технический писатель|системный администратор|"
               r"администратор (?:1[сc]|баз)|database|\bdba\b|техническ\w+ поддержк|ux/ui|ui/ux|\bit\b|it-|\bcto\b|тимлид|team ?lead|"
               r"веб|\bweb\b|frontend|backend|fullstack")
# для стажировок с общим названием («Стажировка в Греции») смотрим начало описания, но строже
IT_DESC_RX = r"разработчик|программист|developer|software|devops|\bpython\b|\bjava\b|machine learning|data scientist|информационн\w+ технолог"
# для обычных названий без направления: только явные технологии (слово «разработчик» в описании часто относится к работодателю)
IT_DESC_STRICT = r"\bpython\b|\bjava\b|\bphp\b|\bc\+\+|\bc#|golang|\bsql\b|kubernetes|docker|\breact\b|\bvue\b|\bdjango\b"
