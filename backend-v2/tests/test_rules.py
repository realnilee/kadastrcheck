"""База знаний, балл готовности, проверка текстов модели, окружение — без сети."""

import asyncio

import pytest

from app import db, field_config, jobs
from app.services import ai_texts, knowledge, llm_provider, readiness
from app.services import location as loc_svc
from conftest import OFFICE

FLAT = {"address": "Санкт-Петербург, Невский пр., 10", "area": "78", "price": "14 900 000",
        "cadastral": "78:31:0001001:123", "floors": "5/9", "owners": "1", "hasEgrn": True, "photos": "12"}


# --- база знаний ---


def test_knowledge_entries_are_consistent():
    entries = knowledge.load()
    assert len({e.id for e in entries}) == len(entries)
    for e in entries:
        for key in e.when:
            assert key in field_config.FIELDS_BY_KEY, f"{e.id}: неизвестное поле {key}"
        if e.legal:
            assert e.source, f"{e.id}: у юридической записи нет источника"
        assert e.legal_checked is False, f"{e.id}: юрист ещё ничего не проверял"
        if e.kind == "pitfall":
            assert e.how, f"{e.id}: у подводного камня нет «как исправить»"
    # хотя бы ~10 записей на каждый тип, как в плане MVP
    for t in field_config.TYPES:
        assert sum(1 for e in entries if t in e.types) >= 10


def test_hotel_management_models_all_covered():
    options = field_config.FIELDS_BY_KEY["management"].options
    for option in options:
        hits = knowledge.select("investment", {"management": option})
        assert any(e.id.startswith("hotel.") for e in hits), option


def test_conditions():
    ids = {e.id for e in knowledge.select("private", {"minors": True, "owners": "2"})}
    assert {"private.minors", "private.several_owners", "common.egrn_missing"} <= ids
    assert "private.simple_ownership" not in ids
    ids = {e.id for e in knowledge.select("private", {"owners": "1", "hasEgrn": True})}
    assert "private.simple_ownership" in ids and "common.egrn_missing" not in ids


# --- балл готовности ---


def test_complete_flat_scores_high_and_breakdown_sums():
    ev = readiness.evaluate("private", FLAT, None, "none")
    assert ev.score == sum(g for _, g, _ in ev.breakdown)
    assert dict((l, g) for l, g, _ in ev.breakdown)["Документы"] == 25
    assert ev.score >= 80


def test_minors_lower_legal_and_suggest_fix():
    ev = readiness.evaluate("private", {**FLAT, "minors": True}, None, "none")
    legal = dict((l, g) for l, g, _ in ev.breakdown)["Юридическая чистота"]
    assert legal == 20 - 8
    assert any("несовершеннолетние" in i.title.lower() for i in ev.improvements)


def test_empty_legal_section_is_capped():
    values = {k: v for k, v in FLAT.items() if k != "owners"}
    ev = readiness.evaluate("private", values, None, "none")
    assert dict((l, g) for l, g, _ in ev.breakdown)["Юридическая чистота"] == readiness.LEGAL_NO_DATA_CAP


def test_improvements_sorted_and_photos():
    ev = readiness.evaluate("commercial", {**OFFICE, "hasEgrn": False, "photos": "4"}, None, "none")
    points = [i.points for i in ev.improvements]
    assert points == sorted(points, reverse=True)
    assert ev.improvements[0].title == "Загрузить выписку ЕГРН"
    assert dict((l, g) for l, g, _ in ev.breakdown)["Фото и материалы"] == 7


def test_location_states():
    assert dict((l, g) for l, g, _ in readiness.evaluate("private", FLAT, None, "not_found").breakdown)["Локация"] == 0
    assert dict((l, g) for l, g, _ in readiness.evaluate("private", FLAT, None, "pending").breakdown)["Локация"] == 10
    eco = {"address": "Карелия, пос. Сосновый", "format": "Эко-отель / экопарк", "stage": "Готово"}
    empty = {"fetched_at": 0, "radius_m": 1000, "nearest": {}, "counts_near": {}, "counts_radius": {}}
    loc = dict((l, g) for l, g, _ in readiness.evaluate("investment", eco, empty, "ok").breakdown)["Локация"]
    assert loc == readiness.ECO_LOCATION_FLOOR


# --- проверка текстов модели ---


def test_check_text_numbers_and_banned_phrases():
    facts = "- Площадь: 120 м²\n- Цена: 18 500 000 ₽\n- Транспорт: Метро в 4 минутах пешком"
    allowed = ai_texts.allowed_numbers(facts)
    assert ai_texts.check_text("Офис 120 м² за 18,5 млн ₽, метро в 4 минутах.", allowed) is None
    assert ai_texts.check_text("Офис 120 м², арендатор до 2028 года.", allowed)
    assert ai_texts.check_text("Гарантированный доход каждый месяц.", allowed)
    assert ai_texts.check_text("Доходность не гарантируется.", allowed) is None
    assert ai_texts.check_text("Доходность 12% годовых.", allowed)


def test_generate_rejects_invented_text(monkeypatch):
    async def fake(system, prompt, **kw):
        return ('```json\n{"about": "Офис 120 м² на Тверской.", "ad": "Офис 120 м², 3 парковочных места.",'
                ' "second": "Надёжное вложение без рисков.", "post": "Офис на Тверской, 120 м²."}\n```')

    monkeypatch.setattr(llm_provider, "generate_json", fake)
    result = asyncio.run(ai_texts.generate("commercial", OFFICE, None))
    assert set(result["texts"]) == {"about", "post"}
    assert set(result["rejected"]) == {"ad", "second"}


# --- окружение ---


def _elements():
    # объект в (55.0, 37.0); 0.001° широты ≈ 111 м
    return [
        {"type": "node", "lat": 55.0027, "lon": 37.0, "tags": {"railway": "subway_entrance"}},
        {"type": "node", "lat": 55.0030, "lon": 37.0, "tags": {"station": "subway", "name": "Тверская"}},
        {"type": "node", "lat": 55.0005, "lon": 37.0, "tags": {"highway": "bus_stop"}},
        *({"type": "node", "lat": 55.001, "lon": 37.001, "tags": {"amenity": "cafe"}} for _ in range(12)),
        {"type": "way", "center": {"lat": 54.997, "lon": 37.0}, "tags": {"leisure": "park", "name": "Сквер"}},
        {"type": "node", "lat": 55.02, "lon": 37.0, "tags": {"amenity": "bank"}},  # дальше радиуса
    ]


def test_summarize_walkability_and_pins():
    loc = loc_svc.summarize(_elements(), 55.0, 37.0, 1000)
    assert loc["nearest"]["metro"]["name"] == "Тверская"
    assert 290 <= loc["nearest"]["metro"]["distance_m"] <= 310
    assert loc["counts_near"]["food"] == 12
    assert "bank" not in loc["counts_radius"]
    assert loc_svc.walkability(loc) == 4 + 3 + 1  # метро ≤500, 12 точек рядом, парк
    pins = loc_svc.pins(loc, 55.0, 37.0, "Тверская 18")
    assert pins[0] == {"label": "Тверская 18", "left": 50.0, "top": 54.0, "good": False}
    metro = pins[1]
    assert metro["label"].startswith("Метро «Тверская»") and metro["top"] < 54  # к северу — выше на схеме


# --- фоновая задача ---


def test_job_pipeline_and_recovery(monkeypatch):
    uid = db.create_user("x@example.com", "hash", "Икс")
    obj_id = db.create_object(uid, "commercial", "review", OFFICE, 4)

    async def geocode(address):
        return {"lat": 55.0, "lng": 37.0, "display_name": address, "address": {"city": "Москва"}}

    async def surroundings(lat, lng, radius):
        return loc_svc.summarize(_elements(), lat, lng, radius)

    async def llm(system, prompt, **kw):
        return '{"about": "Офис 120 м².", "ad": "Офис 120 м².", "second": "Офис 120 м².", "post": "Офис 120 м²."}'

    monkeypatch.setattr(loc_svc, "geocode", geocode)
    monkeypatch.setattr(loc_svc, "fetch_surroundings", surroundings)
    monkeypatch.setattr(llm_provider, "generate_json", llm)
    asyncio.run(jobs.process(obj_id))
    obj = db.get_object_any_owner(obj_id)
    assert obj["location_status"] == "ok" and obj["lat"] == 55.0
    assert obj["ai_status"] == "ready" and obj["ai"]["texts"]["ad"] == "Офис 120 м²."

    db.set_ai_status(obj_id, "pending")  # как будто сервер упал посреди генерации
    jobs.recover_after_restart()  # BACKGROUND_JOBS=false: только сброс статуса
    assert db.get_object_any_owner(obj_id)["ai_status"] == "none"


@pytest.mark.parametrize("raw,expected", [
    ("8 (916) 123-45-67", "+7 (916) 123-45-67"),
    ("9161234567", "+7 (916) 123-45-67"),
    ("@marina_k", "@marina_k"),
    ("marina_k", "@marina_k"),
    ("@ab", None),
    ("123", None),
])
def test_contact_normalization(raw, expected):
    from app.routers.public import normalize_contact

    assert normalize_contact(raw) == expected


def test_claim_words_only_if_in_facts():
    facts = "- Площадь: 120 м²\n- Рядом (OpenStreetMap): Парковка рядом, Парк рядом"
    allowed = ai_texts.allowed_numbers(facts)
    assert ai_texts.check_text("Офис в центре Москвы.", allowed, facts)
    assert ai_texts.check_text("Уютное место для отдыха.", allowed, facts)
    assert ai_texts.check_text("Офис 120 м², рядом парковка и парк.", allowed, facts) is None


def test_clean_text_removes_emoji_hashtags_exclamations():
    assert ai_texts.clean_text("Офис на Тверской! 📍 #инвестиции #офис") == "Офис на Тверской."


def test_address_variants_expand_abbreviations_safely():
    from app.services.nominatim_client import address_variants

    assert address_variants("Санкт-Петербург, Московский пр., 171")[-1] == "Санкт-Петербург, Московский проспект, 171"
    assert address_variants("г. Казань, пр-т Победы, д. 5")[-1] == "Казань, проспект Победы, 5"
    assert address_variants("Москва, Тверская, 18") == ["Москва, Тверская, 18"]


def test_geocode_candidate_scoring():
    from app.services import nominatim_client as n

    parsed = n.parse_address("Москва, ул. Тверская, 18")
    wrong = {"address": {"road": "1-я Тверская-Ямская улица", "house_number": "18"}}
    right = {"address": {"road": "Тверская улица", "house_number": "18"}}
    assert n._score(wrong, parsed) == 1
    assert n._score(right, parsed) == 3
    assert n.parse_address("Республика Карелия, Сортавала") is None


@pytest.mark.parametrize("address,expected", [
    ("Москва, ул. Тверская, 18", ("Москва", "Тверская 18")),
    ("г Москва, ул Тверская, д 901", ("Москва", "Тверская 901")),
    ("Санкт-Петербург, Московский пр., 171", ("Санкт-Петербург", "Московский пр. 171")),
    ("Республика Карелия, Сортавала", ("Республика Карелия", "Сортавала")),
])
def test_split_address_handles_dadata_format(address, expected):
    from app.services.facts import split_address

    assert split_address(address) == expected
