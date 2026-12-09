"""Тексты объявления от LLM (описание для страницы, объявление, текст для инвестора/покупателя,
короткий пост) — с проверкой ответа перед сохранением.

Модель получает только публичные факты (facts.py) и строгие запреты. Ответ проверяется кодом:
- каждое число в тексте должно встречаться в фактах (иначе модель что-то выдумала);
- запрещены обещания доходности и «гарантии» (38-ФЗ «О рекламе», см. knowledge/investment.yaml).
Текст, не прошедший проверку, заменяется шаблонным (facts.template_texts) — пользователь
никогда не видит непроверенный текст модели.
"""

import hashlib
import json
import re

from . import facts as facts_svc
from . import llm_provider

TEXT_KEYS = ("about", "ad", "second", "post")
_MAX_LEN = {"about": 700, "ad": 700, "second": 700, "post": 280}

_SYSTEM = """Ты — менеджер по продаже недвижимости в России. Пишешь тексты для карточки объекта.
Правила, нарушать которые нельзя:
1. Используй ТОЛЬКО факты из списка. Не добавляй ни одного числа, срока, названия, свойства или
   преимущества, которого нет в фактах. Если факта нет — просто не упоминай эту тему.
2. Не обещай и не гарантируй доходность, окупаемость, рост цены. Не пиши «гарантированно»,
   «без рисков», «надёжное вложение».
3. Не давай юридических и налоговых советов.
4. Не добавляй оценок и свойств, которых нет в фактах: «в центре», «уютный», «престижный»,
   «уникальный», «отличный ремонт», «рядом природа» — только если это прямо есть в фактах.
5. Пиши по-русски, коротко и по делу, без восклицательных знаков, эмодзи и хэштегов.
Ответ — строго JSON-объект с ключами:
"about" — описание для страницы объекта, 2–3 предложения;
"ad" — текст объявления, 2–4 предложения;
"second" — текст {second_hint}, 2–3 предложения;
"post" — короткий пост для мессенджера, одно предложение до 200 символов."""

_BANNED = [
    re.compile(r"(?<!не )гарант", re.IGNORECASE),
    re.compile(r"без\s+риск", re.IGNORECASE),
    re.compile(r"надёжн\w*\s+(вложен|инвест)", re.IGNORECASE),
    re.compile(r"окупа\w*\s+за", re.IGNORECASE),
    re.compile(r"доходност\w*\s*(—|-|:)?\s*\d", re.IGNORECASE),
    re.compile(r"\d+\s*%\s*годовых", re.IGNORECASE),
]
# Оценочные и «рекламные» слова, которые модель любит добавлять от себя («в центре», «уютный»).
# Разрешены, только если такое же слово уже есть в фактах — иначе это выдуманное свойство.
_CLAIM_WORDS = [
    r"центр", r"уютн", r"престижн", r"элитн", r"уникальн", r"идеальн", r"лучш", r"шанс", r"выгодн",
    r"панорамн", r"тих", r"светл", r"просторн", r"евроремонт", r"дизайнерск", r"роскошн", r"видов",
    r"ремонт", r"мебел", r"инвестиционн\w* потенциал", r"рост\w* цен", r"транспортн\w* узл",
    r"готов\w* к сдаче", r"отдых", r"природ", r"лес", r"озер", r"мор", r"парков", r"охран",
]
_EMOJI = re.compile("[\U0001F000-\U0001FFFF\u2600-\u27BF\uFE0F]")
_HASHTAG = re.compile(r"(?<!\w)#\w+")
_NUMBER = re.compile(r"\d[\d\s ]*(?:[.,]\d+)?")


def _norm_number(raw: str) -> str:
    s = re.sub(r"[\s ]", "", raw).replace(",", ".")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


def allowed_numbers(source_text: str) -> set[str]:
    nums = {_norm_number(m.group()) for m in _NUMBER.finditer(source_text)}
    # «18 500 000» в фактах разрешает и сокращённые формы «18,5 млн», «18500 тыс.».
    extra = set()
    for n in nums:
        try:
            value = float(n)
        except ValueError:
            continue
        for div in (1_000, 1_000_000):
            if value >= div:
                extra.add(_norm_number(f"{value / div:.1f}"))
                extra.add(_norm_number(f"{value / div:.0f}"))
    return nums | extra


def clean_text(text: str) -> str:
    """Убирает то, что модель добавляет вопреки инструкции, но что безопасно вычистить
    механически: эмодзи, хэштеги, восклицательные знаки, лишние пробелы."""
    text = _HASHTAG.sub("", _EMOJI.sub("", text)).replace("!", ".")
    text = re.sub(r"\s+([.,;:])", r"\1", " ".join(text.split()))
    return re.sub(r"\.{2,}", ".", text).strip()


def check_text(text: str, allowed: set[str], facts_text: str = "") -> str | None:
    """Причина отказа или None, если текст можно показывать."""
    lowered_facts = facts_text.lower()
    for word in _CLAIM_WORDS:
        pattern = re.compile(rf"\b{word}", re.IGNORECASE)
        if pattern.search(text) and not pattern.search(lowered_facts):
            return f"свойство не из фактов: «{pattern.search(text).group()}…»"
    for pattern in _BANNED:
        if pattern.search(text):
            return f"запрещённая формулировка: {pattern.pattern}"
    for m in _NUMBER.finditer(text):
        n = _norm_number(m.group())
        if n and n not in allowed:
            return f"число {m.group().strip()} отсутствует в фактах"
    return None


def input_hash(obj_type: str, values: dict, location: dict | None) -> str:
    facts = facts_svc.fact_list(obj_type, values, location)
    return hashlib.sha256(json.dumps(facts, ensure_ascii=False).encode()).hexdigest()[:16]


def _parse_json(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.MULTILINE).strip()
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end < start:
        raise ValueError("в ответе нет JSON")
    data = json.loads(raw[start : end + 1])
    if not isinstance(data, dict):
        raise ValueError("ответ не объект")
    return data


async def generate(obj_type: str, values: dict, location: dict | None) -> dict:
    """{"texts": {about, ad, second, post}, "rejected": {ключ: причина}, "model": ...}.
    Бросает llm_provider.LlmError, если модель недоступна, и ValueError на мусорный ответ."""
    from .. import config

    facts = facts_svc.fact_list(obj_type, values, location)
    facts_text = facts_svc.facts_text(facts)
    templates = facts_svc.template_texts(obj_type, values, location)
    second_hint = "для инвестора" if templates["second_label"] == "Для инвестора" else "для покупателя"

    raw = await llm_provider.generate_json(
        _SYSTEM.replace("{second_hint}", second_hint),
        f"Факты об объекте:\n{facts_text}\n\nНапиши тексты по правилам. Ответ — только JSON.",
        timeout=180,
        temperature=0.3,
    )
    data = _parse_json(raw)

    allowed = allowed_numbers(facts_text)
    texts: dict[str, str] = {}
    rejected: dict[str, str] = {}
    for key in TEXT_KEYS:
        value = data.get(key)
        if not isinstance(value, str) or not value.strip():
            rejected[key] = "модель не вернула текст"
            continue
        value = clean_text(value)[: _MAX_LEN[key]]
        reason = check_text(value, allowed, facts_text)
        if reason:
            rejected[key] = reason
        else:
            texts[key] = value
    model = config.ANTHROPIC_MODEL if config.LLM_PROVIDER == "anthropic" else config.OLLAMA_MODEL
    return {"texts": texts, "rejected": rejected, "model": model}
