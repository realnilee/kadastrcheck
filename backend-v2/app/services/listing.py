"""Публичная страница объекта (GET /api/public/objects/{id}) — строится бэкендом из полей
мастера, отдельный редактор не нужен (вопрос 5 из API_CONTRACT.md). Видна только у
опубликованных объектов. Готовые ответы чата собираются из тех же фактов — без LLM."""

from .. import schemas
from ..field_config import parse_number
from . import facts as facts_svc
from . import formatting as fmt
from . import knowledge, readiness
from . import location as loc_svc
from .report import DISCLAIMER

PUBLIC_STATUSES = ("published",)

FALLBACK_ANSWER = (
    "Точно ответить не могу: в карточке объекта нет этих данных. "
    "Оставьте контакт в форме рядом — собственник ответит лично."
)


def _chips(obj_type: str, values: dict) -> list[schemas.Chip]:
    chips = [schemas.Chip(label=facts_svc.TYPE_CHIP_LABELS[obj_type], tone="info")]
    if obj_type == "commercial" and values.get("tenants") == facts_svc.TENANT_YES:
        chips.append(schemas.Chip(label="С арендатором", tone="ok"))
    if obj_type == "investment" and values.get("stage"):
        chips.append(schemas.Chip(label=values["stage"], tone="acc"))
    if values.get("hasEgrn") is True:
        chips.append(schemas.Chip(label="Выписка ЕГРН", tone="ok"))
    return chips


def _facts(obj_type: str, values: dict) -> list[schemas.Fact]:
    out: list[schemas.Fact] = []
    area = parse_number(values.get("area"))
    if area:
        out.append(schemas.Fact(value=f"{fmt.number(area)} м²", label="площадь"))
    if obj_type == "commercial":
        if power := parse_number(values.get("power")):
            out.append(schemas.Fact(value=f"{fmt.number(power)} кВт", label="мощность"))
        noi = parse_number(values.get("noi"))
        if noi and values.get("tenants") == facts_svc.TENANT_YES:
            out.append(schemas.Fact(value=fmt.money_short(noi), label="арендный доход в месяц"))
        if values.get("premisesKind"):
            out.append(schemas.Fact(value=values["premisesKind"], label="вид помещения"))
    elif obj_type == "private":
        if (fl := values.get("floors")) and "/" in str(fl):
            floor, total = str(fl).split("/")
            out.append(schemas.Fact(value=f"{floor} из {total}", label="этаж"))
    elif obj_type == "investment":
        if values.get("format"):
            out.append(schemas.Fact(value=values["format"], label="формат"))
        if values.get("stage"):
            out.append(schemas.Fact(value=values["stage"], label="стадия"))
    return out[:4]


def quick_answers(obj: dict) -> list[schemas.ChatQuick]:
    """Готовые ответы только из фактов карточки. Формулировки без обещаний и без юридических
    выводов; где данных нет — честно предлагаем оставить контакт."""
    obj_type, values = obj["type"], obj["values"]
    location = obj["location"] if obj["location_status"] == "ok" else None
    price = parse_number(values.get("price"))
    area = parse_number(values.get("area"))
    out: list[schemas.ChatQuick] = []

    if price:
        per = f", это {fmt.money(price / area)} за м²" if area else ""
        out.append(schemas.ChatQuick(
            question="Сколько стоит объект?",
            answer=f"Цена {fmt.money(price)}{per}. Торг и условия оплаты обсуждаются с собственником.",
        ))
    if obj_type == "commercial" and values.get("tenants") == facts_svc.TENANT_YES:
        noi = parse_number(values.get("noi"))
        income = f" По данным собственника, арендный доход {fmt.money(noi)} в месяц." if noi else ""
        out.append(schemas.ChatQuick(
            question="А какая будет доходность?",
            answer=(
                f"Гарантировать доходность я не могу.{income} Итог зависит от налогов и расходов на "
                "содержание. Оставьте контакт, и собственник пришлёт расчёт с допущениями."
            ),
        ))
    if obj_type == "investment":
        m = values.get("management")
        answer = (
            f"По данным собственника, модель управления — {m.lower()}. Подробные условия договора собственник покажет по запросу."
            if m else "Модель управления собственник ещё не указал. Оставьте контакт, и он ответит лично."
        )
        out.append(schemas.ChatQuick(question="Кто будет управлять объектом?", answer=answer))
        out.append(schemas.ChatQuick(
            question="Какая доходность?",
            answer=(
                "Гарантировать доходность я не могу, и сервис не принимает деньги инвесторов. "
                "Оставьте контакт — собственник пришлёт расчёт с допущениями и условия участия."
            ),
        ))
    if location and (phrase := facts_svc.transit_phrase(location)):
        pills = loc_svc.pills(location)
        around = f" Рядом: {', '.join(pills[:4]).lower()}." if pills else ""
        out.append(schemas.ChatQuick(
            question="Что рядом с объектом?",
            answer=f"{phrase}.{around} Данные OpenStreetMap.",
        ))
    out.append(schemas.ChatQuick(
        question="Что с документами?",
        answer=(
            "По данным собственника, выписка ЕГРН готова, её можно получить по запросу."
            if values.get("hasEgrn") is True
            else "Документы собственник покажет по запросу. Оставьте контакт в форме рядом."
        ),
    ))
    out.append(schemas.ChatQuick(
        question="Как посмотреть объект?",
        answer="Оставьте контакт в форме рядом — собственник ответит и согласует время показа.",
    ))
    return out[:5]


def build(obj: dict) -> schemas.PublicListing:
    obj_type, values = obj["type"], obj["values"]
    location = obj["location"] if obj["location_status"] == "ok" else None
    evaluation = readiness.evaluate(obj_type, values, location, obj["location_status"])
    templates = facts_svc.template_texts(obj_type, values, location)
    ai = (obj.get("ai") or {}).get("texts", {}) if obj.get("ai_status") == "ready" else {}

    advantages: list[str] = []
    if location and (phrase := facts_svc.transit_phrase(location)):
        advantages.append(phrase)
    if location:
        pills = loc_svc.pills(location)
        if pills:
            advantages.append("Рядом: " + ", ".join(pills[:3]).lower())
    advantages += [knowledge.render(e.title, values) for e in evaluation.advantages]

    must_know = [knowledge.render(e.public, values) for e in evaluation.pitfalls + evaluation.advantages if e.public]

    price = parse_number(values.get("price")) or 0
    area = parse_number(values.get("area"))
    title, _ = facts_svc.titles(obj_type, values)
    pins = (
        loc_svc.pins(location, obj["lat"], obj["lng"], facts_svc.split_address(values.get("address", ""))[1] or title)
        if location and obj.get("lat") is not None
        else []
    )

    return schemas.PublicListing(
        object_id=obj["id"],
        chips=_chips(obj_type, values),
        headline=facts_svc.headline(obj_type, values, location),
        address=values.get("address", ""),
        facts=_facts(obj_type, values),
        about=ai.get("about") or templates["about"],
        advantages=advantages[:5],
        must_know=must_know[:5],
        price=int(price),
        price_label=fmt.money(price) if price else "цена по запросу",
        price_per_unit=f"{fmt.money(price / area)} за м²" if price and area else "",
        pins=[schemas.MapPin(**p) for p in pins],
        chat=schemas.ChatConfig(
            greeting=(
                "Здравствуйте! Я помощник по этому объекту и отвечаю по данным собственника. "
                "Что вас интересует?"
            ),
            quick=quick_answers(obj),
        ),
        lat=obj.get("lat"),
        lng=obj.get("lng"),
        disclaimer=DISCLAIMER,
    )
