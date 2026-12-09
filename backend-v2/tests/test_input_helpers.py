"""Подсказки адреса, данные ЕГРН по кадастровому номеру, предварительный балл — без сети."""

import asyncio
import time

import pytest

from app import config, db, jobs
from app.services import address_suggest, cadastre
from app.services import location as loc_svc
from conftest import OFFICE, create_object

NSPD_RESPONSE = {
    "data": {
        "features": [
            {"properties": {"categoryName": "Земельные участки ЕГРН", "options": {"cad_num": "77:01:0001064:1", "land_record_area": "900"}}},
            {"properties": {
                "categoryName": "Помещения",
                "descr": "77:01:0001064:1180",
                "options": {
                    "cad_num": "77:01:0001064:1180",
                    "readable_address": "г. Москва, ул. Тверская, д. 18, пом. 1",
                    "build_record_area": "118.4",
                    "purpose": "Нежилое",
                    "params_type": "Помещение",
                    "cost_value": "41250000.55",
                    "status": "Учтенный",
                },
            }},
        ]
    }
}


@pytest.fixture(autouse=True)
def _clean_caches():
    address_suggest.reset()
    cadastre.reset()
    yield


def test_parse_nspd_picks_matching_object():
    data = cadastre.parse_nspd(NSPD_RESPONSE, "77:01:0001064:1180")
    assert data["address"] == "г. Москва, ул. Тверская, д. 18, пом. 1"
    assert data["area_m2"] == 118.4 and data["purpose"] == "Нежилое"
    assert data["cadastral_cost"] == pytest.approx(41250000.55)
    assert data["category"] == "Помещения"
    assert cadastre.parse_nspd({"data": {"features": []}}, "77:01:0001064:1180") is None


def test_cadastre_endpoint_found(owner, monkeypatch):
    async def nspd(number):
        return cadastre.parse_nspd(NSPD_RESPONSE, number)

    monkeypatch.setattr(cadastre, "_nspd", nspd)
    res = owner.get("/api/cadastre/77:01:0001064:1180").json()
    assert res["found"] is True and res["source"] == "НСПД (Росреестр)"
    assert res["data"]["areaM2"] == 118.4 and res["data"]["purpose"] == "Нежилое"


def test_cadastre_unavailable_explains_and_falls_back(owner, monkeypatch):
    async def blocked(number):
        raise cadastre.CadastreUnavailable("ConnectError")

    monkeypatch.setattr(cadastre, "_nspd", blocked)
    res = owner.get("/api/cadastre/77:01:0001064:1180").json()
    assert res["found"] is False and "российским" in res["message"]

    async def dadata(number):
        return {"address": "г Москва, ул Тверская, д 18", "lat": 55.76, "lng": 37.6, "cadastral": number}

    monkeypatch.setattr(config, "DADATA_API_KEY", "test")
    monkeypatch.setattr(cadastre, "_dadata", dadata)
    res = owner.get("/api/cadastre/77:01:0001064:1180").json()
    assert res["found"] is True and res["source"].startswith("DaData")
    assert res["data"]["address"].startswith("г Москва") and res["data"]["areaM2"] is None


def test_cadastre_validation_and_auth(client, owner):
    assert owner.get("/api/cadastre/12345").status_code == 422
    owner.post("/api/auth/logout")
    assert owner.get("/api/cadastre/77:01:0001064:1180").status_code == 401


def test_suggest_uses_dadata_then_caches(owner, monkeypatch):
    calls = []

    async def dadata(q, limit):
        calls.append(q)
        return [{"value": "г Москва, ул Тверская, д 7", "lat": 55.757, "lng": 37.61, "exact": True,
                 "cadastral": "77:01:0001001:999", "source": "DaData"}]

    monkeypatch.setattr(config, "DADATA_API_KEY", "test")
    monkeypatch.setattr(address_suggest, "_dadata", dadata)
    first = owner.get("/api/address/suggest", params={"q": "тверская 7"}).json()
    owner.get("/api/address/suggest", params={"q": "Тверская  7"})  # тот же запрос после нормализации
    assert first[0]["value"] == "г Москва, ул Тверская, д 7" and first[0]["cadastral"] == "77:01:0001001:999"
    assert len(calls) == 1
    assert owner.get("/api/address/suggest", params={"q": "тв"}).status_code == 422


def test_photon_parsing_keeps_only_russia():
    ru = {"properties": {"countrycode": "RU", "city": "Москва", "street": "Тверская улица", "housenumber": "7"},
          "geometry": {"coordinates": [37.61, 55.757]}}
    de = {"properties": {"countrycode": "DE", "city": "Berlin", "street": "Twerskaja"}, "geometry": {"coordinates": [13, 52]}}
    assert address_suggest._from_photon(ru) == {
        "value": "Москва, Тверская улица, 7", "lat": 55.757, "lng": 37.61, "exact": True, "cadastral": None,
        "source": "OpenStreetMap",
    }
    assert address_suggest._from_photon(de) is None


def test_preview_matches_report_score(owner):
    preview = owner.post("/api/objects/preview", json={"type": "commercial", "values": OFFICE}).json()
    obj = create_object(owner)
    report = owner.get(f"/api/objects/{obj['id']}/report").json()
    assert preview["readiness"] == report["readiness"]  # оба без окружения: локация нейтральная
    assert len(preview["tips"]) <= 4 and preview["pitfalls"] >= 1


def test_hidden_fields_saved_and_validated(owner):
    obj = create_object(owner, {**OFFICE, "lat": "55.757", "lng": "37.61", "egrnArea": "118,4", "egrnSource": "НСПД"})
    form = owner.get(f"/api/objects/{obj['id']}/form").json()
    assert form["values"]["lat"] == "55.757" and form["values"]["egrnSource"] == "НСПД"
    res = owner.post("/api/objects", json={"type": "commercial", "values": {**OFFICE, "lat": "10"}, "status": "review"})
    assert res.status_code == 422 and "lat" in res.json()["fields"]


def test_picked_coordinates_skip_geocoder(monkeypatch):
    uid = db.create_user("x@example.com", "hash", "Икс")
    obj_id = db.create_object(uid, "commercial", "review", {**OFFICE, "lat": "55.757", "lng": "37.61"}, 4)

    async def geocode(address):
        raise AssertionError("координаты из подсказки — геокодер не нужен")

    async def surroundings(lat, lng, radius):
        return loc_svc.summarize([], lat, lng, radius)

    monkeypatch.setattr(loc_svc, "geocode", geocode)
    monkeypatch.setattr(loc_svc, "fetch_surroundings", surroundings)
    asyncio.run(jobs.update_location(db.get_object_any_owner(obj_id)))
    obj = db.get_object_any_owner(obj_id)
    assert obj["location_status"] == "ok" and obj["lat"] == 55.757
    assert obj["location"]["geocoded"]["exact"] is True


def test_report_compares_area_with_egrn(owner):
    ok = create_object(owner, {**OFFICE, "area": "120", "egrnArea": "118.4", "egrnSource": "НСПД (Росреестр)"})
    titles = [a["title"] for a in owner.get(f"/api/objects/{ok['id']}/report").json()["advantages"]]
    assert "Площадь совпадает с ЕГРН" in titles
    bad = create_object(owner, {**OFFICE, "area": "150", "egrnArea": "118.4", "egrnSource": "НСПД (Росреестр)"})
    pitfalls = owner.get(f"/api/objects/{bad['id']}/report").json()["pitfalls"]
    assert pitfalls[0]["title"].startswith("Площадь в карточке (150 м²) не совпадает с ЕГРН")


def test_dashboard_week_cards_ignore_chart_period(owner):
    obj = create_object(owner)
    owner.post(f"/api/objects/{obj['id']}/publish")
    now = time.time()
    for days_ago in (1, 2, 10, 20):
        lead = db.create_lead(obj["id"], name="Тест", contact="@test_user", role="Покупатель", source="page")
        db.execute("UPDATE leads SET created_at = ? WHERE id = ?", (now - days_ago * 86400, lead["id"]))
    d = owner.get("/api/dashboard?period=30d").json()
    assert d["leadsWeek"] == 2           # карточка «за неделю» — только последние 7 дней
    assert d["sourcesTotal"] == 4        # график — за выбранные 30 дней
    assert d["leadsDelta"] == "↑ 100%"   # 2 на этой неделе против 1 на прошлой (10 дней назад)


def test_suggest_unavailable_is_not_empty_result(owner, monkeypatch):
    async def down(q, limit):
        raise address_suggest.SuggestUnavailable("timeout")

    monkeypatch.setattr(address_suggest, "_photon", down)
    res = owner.get("/api/address/suggest", params={"q": "тверская 7"})
    assert res.status_code == 503 and "недоступны" in res.json()["detail"]
