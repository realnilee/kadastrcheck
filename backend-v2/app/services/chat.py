"""Чат на публичной странице: «вопрос → ответ» без памяти диалога (прототип из плана MVP).

Порядок ответа:
1. вопрос совпал с готовым (кнопки чата) — готовый ответ из фактов, без LLM;
2. иначе — LLM, которой даны ТОЛЬКО публичные факты карточки и пометки «важно знать»;
   ответ проверяется так же, как тексты объявления (числа только из фактов, без гарантий);
3. модель недоступна, ответ не прошёл проверку или модель сама не знает — честный отказ
   с предложением оставить контакт.
Контакты из вопроса (телефоны, почта, @ники) вырезаются до отправки в модель: персональные
данные в LLM не отправляем (152-ФЗ, см. «Мнение_по_реализации», раздел 14).
"""

import re

from . import ai_texts, listing, llm_provider
from . import facts as facts_svc

_PHONE = re.compile(r"(?:\+7|8)[\s\-()]*\d(?:[\s\-()]*\d){9}")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_HANDLE = re.compile(r"(?<!\w)@[A-Za-z][A-Za-z0-9_]{3,31}")
_UNKNOWN_MARK = "НЕТ_ДАННЫХ"

_SYSTEM = f"""Ты — помощник на странице объекта недвижимости. Отвечаешь покупателю коротко, 1–3 предложения, по-русски.
Отвечай ТОЛЬКО по фактам из списка. Не придумывай ни чисел, ни сроков, ни свойств объекта.
Не обещай доходность, не давай юридических и налоговых советов — предложи уточнить у собственника и юриста.
Если ответа в фактах нет, ответь ровно одним словом: {_UNKNOWN_MARK}"""


def strip_personal_data(text: str) -> str:
    text = _PHONE.sub("[телефон]", text)
    text = _EMAIL.sub("[почта]", text)
    return _HANDLE.sub("[контакт]", text)


def normalize(question: str) -> str:
    q = re.sub(r"[^\w\s]", " ", question.lower().replace("ё", "е"))
    return " ".join(q.split())


# Темы, на которые всегда отвечаем готовым ответом, даже если вопрос сформулирован иначе:
# про доходность модель не должна рассуждать вообще, а про цену и документы есть точный ответ.
_TOPICS = [
    (re.compile(r"доходн|окупа|прибыл|процент|рентабельн|заработ"), "доходность"),
    (re.compile(r"сколько стоит|цен[аыу]|стоимост"), "сколько стоит"),
    (re.compile(r"документ|егрн|выписк"), "документ"),
    (re.compile(r"посмотреть|показ|осмотр"), "посмотреть"),
]


def _quick_match(norm: str, quick: list) -> str | None:
    for q in quick:
        if normalize(q.question) == norm:
            return q.answer
    for pattern, marker in _TOPICS:
        if pattern.search(norm):
            for q in quick:
                if marker in q.question.lower():
                    return q.answer
    return None


async def answer(obj: dict, message: str) -> tuple[str, str]:
    """(текст ответа, answered_by: quick | llm | fallback)."""
    message = message.strip()
    norm = normalize(message)
    quick = _quick_match(norm, listing.quick_answers(obj))
    if quick:
        return quick, "quick"

    location = obj["location"] if obj["location_status"] == "ok" else None
    built = listing.build(obj)
    facts = facts_svc.fact_list(obj["type"], obj["values"], location)
    context = facts_svc.facts_text(facts)
    if built.must_know:
        context += "\nВажно знать:\n" + "\n".join(f"- {m}" for m in built.must_know)

    try:
        raw = await llm_provider.generate_text(
            _SYSTEM,
            f"Факты об объекте:\n{context}\n\nВопрос покупателя: {strip_personal_data(message)}",
            timeout=60,
            temperature=0.2,
        )
    except llm_provider.LlmError:
        return listing.FALLBACK_ANSWER, "fallback"

    reply = ai_texts.clean_text(raw)[:600]
    if not reply or _UNKNOWN_MARK in reply:
        return listing.FALLBACK_ANSWER, "fallback"
    if ai_texts.check_text(reply, ai_texts.allowed_numbers(context), context):
        return listing.FALLBACK_ANSWER, "fallback"
    return reply, "llm"
