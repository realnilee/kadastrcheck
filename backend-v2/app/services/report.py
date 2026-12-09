"""Отчёт по объекту (GET /api/objects/{id}/report) — собирается на лету при каждом запросе:
правила и балл считаются за миллисекунды, тяжёлые части (окружение, тексты модели) берутся
из того, что уже посчитала фоновая задача (jobs.py). Поэтому отчёт есть всегда, даже пока
модель ещё пишет тексты, — фронтенд видит это по полю aiStatus."""

import time

from .. import schemas
from . import facts as facts_svc
from . import formatting as fmt
from . import knowledge, readiness
from . import location as loc_svc

DISCLAIMER = (
    "Это не юридическая консультация. Подводные камни подобраны по базе знаний КадастрИО, "
    "которую ещё не проверил юрист. Перед сделкой проверьте объект у юриста или нотариуса."
)


def _location_advantages(obj_type: str, location: dict) -> list[schemas.ReportPoint]:
    source = f"OpenStreetMap, на {fmt.date_ru(location['fetched_at'])}"
    near = location.get("nearest", {})
    cn = location.get("counts_near", {})
    out: list[schemas.ReportPoint] = []
    transit = loc_svc.nearest_transit(location)
    if transit and transit[1]["distance_m"] <= 800:
        phrase = facts_svc.transit_phrase(location)
        extras = []
        if cn.get("food"):
            extras.append(f"{cn['food']} {fmt.plural(cn['food'], 'заведение', 'заведения', 'заведений')} питания")
        if cn.get("bank"):
            extras.append(f"{cn['bank']} {fmt.plural(cn['bank'], 'банк', 'банка', 'банков')}")
        text = f"Плюс {' и '.join(extras)} в радиусе {loc_svc.NEAR_M} м." if extras else "Удобно и покупателю, и арендатору."
        out.append(schemas.ReportPoint(title=phrase, text=text, source=source))
    if "park" in near and near["park"]["distance_m"] <= 600:
        name = f" «{near['park']['name']}»" if near["park"].get("name") else ""
        out.append(schemas.ReportPoint(
            title=f"Парк{name} в {near['park']['distance_m']} м",
            text="Зелёная зона рядом — весомый аргумент для семей и арендаторов-кафе.",
            source=source,
        ))
    if obj_type == "private" and location.get("counts_radius", {}).get("school"):
        n = location["counts_radius"]["school"]
        out.append(schemas.ReportPoint(
            title="Школы и детские сады рядом",
            text=f"{n} {fmt.plural(n, 'учреждение', 'учреждения', 'учреждений')} в радиусе {location['radius_m']} м.",
            source=source,
        ))
    return out


def _location_block(location: dict | None, status: str, walk: float | None) -> schemas.ReportLocation:
    if status == "ok" and location:
        transit = loc_svc.nearest_transit(location)
        if transit:
            cat, item = transit
            minutes = fmt.walk_minutes(item["distance_m"])
            float_title = loc_svc.transit_title(cat, item)
            float_sub = f"{minutes} {fmt.plural(minutes, 'минута', 'минуты', 'минут')} пешком"
        else:
            float_title = "Транспорт дальше 1 км"
            float_sub = "по данным OpenStreetMap"
        return schemas.ReportLocation(
            walkability=f"проходимость {fmt.decimal_ru(walk or 0)}",
            float_title=float_title,
            float_sub=float_sub,
            pills=loc_svc.pills(location),
        )
    messages = {
        "pending": ("окружение считается", "Собираем данные об окружении", "обычно до минуты"),
        "not_found": ("окружение не оценено", "Адрес не найден на карте", "уточните город, улицу и дом"),
        "failed": ("окружение не оценено", "OpenStreetMap не ответил", "попробуем ещё раз при сохранении"),
    }
    walkability, title, sub = messages.get(status, ("окружение не оценено", "Укажите адрес", "чтобы оценить окружение"))
    return schemas.ReportLocation(walkability=walkability, float_title=title, float_sub=sub, pills=[])


# Расхождение площади больше этой доли — повод проверить: в карточке может быть общая площадь
# с балконами или округление, а в ЕГРН — площадь по документам.
EGRN_AREA_TOLERANCE = 0.05


def _egrn_check(values: dict) -> list:
    """Сверка введённых данных с данными ЕГРН, подтянутыми по кадастровому номеру в мастере."""
    from ..field_config import parse_number

    source = values.get("egrnSource")
    egrn_area = parse_number(values.get("egrnArea"))
    area = parse_number(values.get("area"))
    if not source:
        return []
    label = f"{source}, данные получены при заполнении карточки"
    if egrn_area and area:
        diff = abs(area - egrn_area) / egrn_area
        if diff > EGRN_AREA_TOLERANCE:
            return [schemas.ReportPitfall(
                severity="warn",
                badge="Проверьте документы",
                title=f"Площадь в карточке ({fmt.number(area)} м²) не совпадает с ЕГРН ({fmt.number(egrn_area)} м²)",
                text="Покупатель и банк сверят площадь с выпиской. Расхождение без объяснения снижает доверие "
                     "и может означать неузаконенную перепланировку.",
                how="Укажите площадь по документам, а фактическую поясните в описании.",
                source=label,
                legal_checked=None,
            )]
        return [schemas.ReportPoint(
            title="Площадь совпадает с ЕГРН",
            text=f"{fmt.number(egrn_area)} м² по данным реестра — покупателю не придётся разбираться с расхождениями.",
            source=label,
        )]
    return [schemas.ReportPoint(title="Кадастровый номер найден в реестре", text="Покупатель сможет сам проверить объект по номеру.", source=label)]


def _summary(evaluation: readiness.Evaluation) -> str:
    score = evaluation.score
    lvl = readiness.level(score)
    first = {
        "good": "Объект готов к продаже.",
        "gaps": "Объект почти готов к продаже, но в карточке есть пробелы.",
        "bad": "Объект пока не готов к выходу на рынок.",
    }[lvl]
    parts = [first]
    top = evaluation.improvements[:3]
    if top:
        gain = min(100 - score, sum(i.points for i in top))
        n = len(top)
        word = {1: "Одна правка добавит", 2: "Две правки добавят", 3: "Три правки добавят"}[n]
        parts.append(f"{word} до +{gain} {fmt.plural(gain, 'балла', 'баллов', 'баллов')}.")
    blocking = [p for p in evaluation.pitfalls if p.severity == "bad"]
    if blocking:
        parts.append("Юридическая сторона требует внимания до выхода на сделку.")
    return " ".join(parts)


def _texts(obj: dict) -> list[schemas.ReportText]:
    templates = facts_svc.template_texts(obj["type"], obj["values"], obj["location"])
    ai = (obj.get("ai") or {}).get("texts", {}) if obj.get("ai_status") == "ready" else {}
    return [
        schemas.ReportText(key="a", label="Объявление", body=ai.get("ad") or templates["ad"]),
        schemas.ReportText(key="b", label=templates["second_label"], body=ai.get("second") or templates["second"]),
        schemas.ReportText(key="c", label="Короткий пост", body=ai.get("post") or templates["post"]),
    ]


def build(obj: dict) -> schemas.Report:
    values, obj_type = obj["values"], obj["type"]
    location = obj["location"] if obj["location_status"] == "ok" else None
    evaluation = readiness.evaluate(obj_type, values, location, obj["location_status"])

    advantages = [
        schemas.ReportPoint(
            title=knowledge.render(e.title, values),
            text=knowledge.render(e.text, values),
            source=knowledge.source_label(e),
        )
        for e in evaluation.advantages
    ]
    if location:
        advantages = _location_advantages(obj_type, location) + advantages

    # Сначала блокирующие, затем влияющие на цену/сроки; внутри — по штрафу.
    ordered = sorted(evaluation.pitfalls, key=lambda e: (e.severity != "bad", -e.penalty))
    pitfalls = [
        schemas.ReportPitfall(
            severity=e.severity,
            badge=e.badge or ("Блокирует сделку" if e.severity == "bad" else "Влияет на цену"),
            title=knowledge.render(e.title, values),
            text=knowledge.render(e.text, values),
            how=e.how,
            source=knowledge.source_label(e),
            legal_checked=e.legal_checked if e.legal else None,
        )
        for e in ordered
    ]

    egrn_points = _egrn_check(values)
    for item in egrn_points:
        if isinstance(item, schemas.ReportPitfall):
            pitfalls.insert(0, item)
        else:
            advantages.insert(0, item)

    geocoded = (location or {}).get("geocoded") or {}
    if location and geocoded.get("exact") is False:
        pitfalls.insert(0, schemas.ReportPitfall(
            severity="warn",
            badge="Проверьте адрес",
            title="Адрес на карте найден приблизительно",
            text=(
                f"Ближайшее совпадение: {geocoded.get('display_name', '')}. Окружение (метро, кафе, "
                "расстояния) посчитано для этой точки — если она не та, цифры в отчёте и на странице будут неверными."
            ),
            how="Уточните адрес в карточке: город, улица и номер дома без сокращений.",
            source="OpenStreetMap Nominatim",
        ))

    return schemas.Report(
        object_id=obj["id"],
        summary=_summary(evaluation),
        advantages=advantages,
        pitfalls=pitfalls,
        improvements=[
            schemas.ReportImprovement(points=i.points, title=i.title, text=i.text)
            for i in evaluation.improvements[:6]
        ],
        texts=_texts(obj),
        score_breakdown=[schemas.ReportScoreItem(label=l, got=g, max=m) for l, g, m in evaluation.breakdown],
        location=_location_block(location, obj["location_status"], evaluation.walkability),
        readiness=evaluation.score,
        ai_status=obj.get("ai_status", "none"),
        location_status=obj["location_status"],
        disclaimer=DISCLAIMER,
        generated_at=fmt.iso(time.time()),
    )


def readiness_score(obj: dict) -> int:
    location = obj["location"] if obj["location_status"] == "ok" else None
    return readiness.evaluate(obj["type"], obj["values"], location, obj["location_status"]).score
