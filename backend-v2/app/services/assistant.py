"""ИИ-менеджер в кабинете: помощник собственника по всем его объектам.

Отличия от чата покупателя (chat.py):
- видит закрытые данные владельца: балл готовности, подводные камни, что исправить, черновики,
  число заявок (без контактов покупателей — они в модель не попадают);
- советует, что сделать с объектами, но так же не обещает доходность и не даёт юридических советов.

Порядок ответа как в chat.py:
1. готовые вопросы (кнопки) — ответ собирается из отчётов правилами, без LLM;
2. свободный вопрос — LLM по сводке объектов; ответ проходит те же проверки, что тексты объявления
   (числа только из сводки, без «гарантий» и выдуманных свойств);
3. модель недоступна или ответ не прошёл проверку — честный отказ со ссылкой на отчёты.
"""

from dataclasses import dataclass

from . import ai_texts, llm_provider
from . import facts as facts_svc
from . import report as report_svc
from .chat import normalize, strip_personal_data

STATUS_LABEL = {"draft": "черновик", "review": "заполнен, не опубликован", "published": "опубликован"}
_UNKNOWN_MARK = "НЕТ_ДАННЫХ"

Q_FIX = "Что исправить в первую очередь?"
Q_PUBLISH = "Какие объекты можно публиковать?"
Q_RISKS = "Есть ли серьёзные риски?"
Q_LEADS = "Где новые заявки?"
QUICK = [Q_FIX, Q_PUBLISH, Q_RISKS, Q_LEADS]

GREETING = "Я вижу ваши объекты, их отчёты и заявки. Спросите, что улучшить, или выберите вопрос ниже."
FALLBACK = (
    "Не нашёл ответа в данных ваших объектов. Откройте отчёт нужного объекта: там разобраны "
    "подводные камни и что даст каждая правка. Юридические вопросы лучше задать юристу."
)
EMPTY = "У вас пока нет объектов. Добавьте первый, и я подскажу, что улучшить."

_SYSTEM = f"""Ты — ИИ-менеджер собственника недвижимости в сервисе КадастрИО. Отвечаешь собственнику коротко, 1–4 предложения, по-русски.
Отвечай ТОЛЬКО по сводке его объектов. Не придумывай ни чисел, ни сроков, ни свойств объектов.
Советуй, что исправить или заполнить, опираясь на пункты «что даст баллы» и «подводные камни».
Объект можно называть по типу или городу («отель», «офис на Тверской»): найди его в сводке по названию.
На вопрос, почему у объекта низкая готовность или как её поднять, перечисли его пункты «что даст баллы» с числом баллов.
Не обещай доходность, рост цены или сроки продажи. Не давай юридических и налоговых советов — предложи обратиться к юристу.
Называй объекты так, как они названы в сводке, в кавычках «».
Если ответа в сводке нет, ответь ровно одним словом: {_UNKNOWN_MARK}"""


@dataclass
class ObjectBrief:
    id: str
    title: str
    status: str
    readiness: int
    improvements: list  # schemas.ReportImprovement, по убыванию баллов
    pitfalls: list  # schemas.ReportPitfall, сначала блокирующие
    leads: int
    new_leads: int


def briefs(objects: list[dict], leads: list[dict]) -> list[ObjectBrief]:
    out = []
    for obj in objects:
        report = report_svc.build(obj)
        _, short_title = facts_svc.titles(obj["type"], obj["values"])
        mine = [l for l in leads if l["object_id"] == obj["id"]]
        out.append(
            ObjectBrief(
                id=obj["id"],
                title=short_title,
                status=obj["status"],
                readiness=report_svc.readiness_score(obj),
                improvements=sorted(report.improvements, key=lambda i: -i.points),
                pitfalls=list(report.pitfalls),
                leads=len(mine),
                new_leads=sum(1 for l in mine if l["status"] == "new"),
            )
        )
    return out


def context_text(items: list[ObjectBrief]) -> str:
    """Сводка для модели: только то, что собственник и так видит в кабинете, без контактов."""
    blocks = []
    for b in items:
        lines = [f"Объект «{b.title}»: {STATUS_LABEL.get(b.status, b.status)}, готовность {b.readiness} из 100, заявок {b.leads} (новых {b.new_leads})."]
        for i in b.improvements[:4]:
            lines.append(f"- что даст баллы: {i.title} (+{i.points}). {i.text}")
        for p in b.pitfalls[:4]:
            kind = "блокирует сделку" if p.severity == "bad" else "влияет на цену или сроки"
            how = f" Как исправить: {p.how}" if p.how else ""
            lines.append(f"- подводный камень ({kind}): {p.title}.{how}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def _quote(title: str) -> str:
    return f"«{title}»"


def answer_fix(items: list[ObjectBrief]) -> str:
    bad = [(b, p) for b in items for p in b.pitfalls if p.severity == "bad"]
    steps = sorted(((b, i) for b in items for i in b.improvements), key=lambda x: -x[1].points)
    if not bad and not steps:
        return "Срочных правок нет: по всем объектам отчёты не находят пробелов."
    parts = []
    if bad:
        b, p = bad[0]
        how = f" {p.how}" if p.how else ""
        parts.append(f"Сначала {_quote(b.title)}: {p.title[0].lower() + p.title[1:]} — это блокирует сделку.{how}")
    if bad:
        # Объект из блокирующего пункта уже назван — советы по баллам даём по остальным
        steps = [(b, i) for b, i in steps if b.id != bad[0][0].id] or steps
    for b, i in steps[: 3 if not bad else 2]:
        parts.append(f"{_quote(b.title)}: {i.title[0].lower() + i.title[1:]} — до +{i.points} к готовности (сейчас {b.readiness}).")
    return " ".join(parts)


def answer_publish(items: list[ObjectBrief]) -> str:
    ready = [b for b in items if b.status == "review" and b.readiness >= 60 and not any(p.severity == "bad" for p in b.pitfalls)]
    published = [b for b in items if b.status == "published"]
    parts = []
    if ready:
        parts.append("Можно публиковать: " + ", ".join(f"{_quote(b.title)} ({b.readiness})" for b in ready) + ".")
    else:
        parts.append("Готовых к публикации неопубликованных объектов нет.")
    if published:
        parts.append("Уже опубликованы: " + ", ".join(_quote(b.title) for b in published) + ".")
    drafts = [b for b in items if b.status == "draft"]
    if drafts:
        parts.append("Черновики сначала нужно дозаполнить: " + ", ".join(_quote(b.title) for b in drafts) + ".")
    return " ".join(parts)


def answer_risks(items: list[ObjectBrief]) -> str:
    bad = [(b, p) for b in items for p in b.pitfalls if p.severity == "bad"]
    if not bad:
        warn = sum(1 for b in items for p in b.pitfalls)
        tail = f" Есть {warn} замечаний, влияющих на цену или сроки: они в отчётах объектов." if warn else ""
        return "Блокирующих сделку рисков не найдено." + tail
    # Один и тот же риск у нескольких объектов — одной строкой, с одним советом
    grouped: dict[str, tuple[list[str], str | None]] = {}
    for b, p in bad:
        names, how = grouped.setdefault(p.title, ([], p.how))
        names.append(_quote(b.title))
    lines = [f"{title}: {', '.join(names)}." + (f" {how}" if how else "") for title, (names, how) in list(grouped.items())[:3]]
    more = f" И ещё {len(grouped) - 3} — в отчётах." if len(grouped) > 3 else ""
    return " ".join(lines) + more + " Это черновая база знаний: перед сделкой сверьтесь с юристом."


def answer_leads(items: list[ObjectBrief]) -> str:
    with_new = [b for b in items if b.new_leads]
    if not with_new:
        total = sum(b.leads for b in items)
        return f"Новых заявок нет. Всего заявок: {total}." if total else "Заявок пока нет. Они появятся, когда опубликуете объект."
    listed = ", ".join(f"{_quote(b.title)} — {b.new_leads}" for b in sorted(with_new, key=lambda b: -b.new_leads))
    return f"Новые заявки ждут ответа: {listed}. Они на экране «Заявки»."


def match_object(norm_question: str, items: list[ObjectBrief]) -> ObjectBrief | None:
    """Объект, названный в вопросе: по основам слов названия («отеля» → «Эко-отель», «Тверской» → «Тверская»)."""
    words = norm_question.split()
    best, best_hits = None, 0
    for b in items:
        stems = {w[:5] for w in normalize(b.title).replace("-", " ").split() if len(w) >= 4}
        hits = sum(1 for st in stems for w in words if w.startswith(st[: max(4, len(st) - 1)]))
        if hits > best_hits:
            best, best_hits = b, hits
    return best


def answer_object(b: ObjectBrief) -> str:
    parts = [f"{_quote(b.title)}: {STATUS_LABEL.get(b.status, b.status)}, готовность {b.readiness} из 100."]
    if b.improvements:
        parts.append("Что поднимет балл: " + "; ".join(f"{i.title[0].lower() + i.title[1:]} (+{i.points})" for i in b.improvements[:3]) + ".")
    bad = [p for p in b.pitfalls if p.severity == "bad"]
    if bad:
        parts.append("Блокирует сделку: " + "; ".join(p.title[0].lower() + p.title[1:] for p in bad[:2]) + ".")
    if not b.improvements and not bad:
        parts.append("Отчёт не находит пробелов.")
    return " ".join(parts) + " Подробности — в отчёте объекта."


_QUICK_ANSWERS = {normalize(Q_FIX): answer_fix, normalize(Q_PUBLISH): answer_publish, normalize(Q_RISKS): answer_risks, normalize(Q_LEADS): answer_leads}


async def answer(objects: list[dict], leads: list[dict], message: str) -> tuple[str, str]:
    """(текст ответа, answered_by: quick | llm | fallback)."""
    if not objects:
        return EMPTY, "quick"
    items = briefs(objects, leads)
    quick = _QUICK_ANSWERS.get(normalize(message))
    if quick:
        return quick(items), "quick"

    context = context_text(items)
    try:
        raw = await llm_provider.generate_text(
            _SYSTEM,
            f"Сводка объектов собственника:\n{context}\n\nВопрос собственника: {strip_personal_data(message.strip())}",
            timeout=60,
            temperature=0.2,
        )
    except llm_provider.LlmError:
        raw = ""
    reply = ai_texts.clean_text(raw)[:700]
    if reply and _UNKNOWN_MARK not in reply and not ai_texts.check_text(reply, ai_texts.allowed_numbers(context), context):
        return reply, "llm"
    # Модель не ответила или ответ не прошёл проверку: если в вопросе назван объект — сводка по нему из отчёта
    named = match_object(normalize(message), items)
    if named:
        return answer_object(named), "quick"
    return FALLBACK, "fallback"
