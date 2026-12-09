from fastapi.testclient import TestClient

from app import main
from app.services import llm_provider
from conftest import create_object, publish, register

LEAD = {"name": "Игорь Макаров", "contact": "8 916 123-45-67", "role": "Инвестор", "consent": True}


def _published(client) -> str:
    obj = create_object(client)
    publish(client, obj["id"])
    return obj["id"]


def test_listing_only_for_published(owner):
    obj = create_object(owner)
    assert owner.get(f"/api/public/objects/{obj['id']}").status_code == 404
    draft = create_object(owner, {"address": "Москва"}, status="draft")
    assert owner.get(f"/api/public/objects/{draft['id']}").status_code == 404
    publish(owner, obj["id"])
    listing = owner.get(f"/api/public/objects/{obj['id']}").json()
    assert listing["headline"] == "Офис 120 м², Тверская 18"
    assert listing["price"] == 18_500_000
    assert listing["priceLabel"] == "18 500 000 ₽"
    assert listing["pricePerUnit"] == "154 167 ₽ за м²"
    assert {"label": "С арендатором", "tone": "ok"} in listing["chips"]
    assert listing["facts"][0] == {"value": "120 м²", "label": "площадь"}
    assert any("НДС" in m for m in listing["mustKnow"])
    assert listing["chat"]["quick"]


def test_listing_never_leaks_private_fields(owner):
    values = {"address": "Санкт-Петербург, Невский пр., 10", "area": "78", "price": "14 900 000",
              "floors": "5/9", "owners": "3", "minors": True, "matcap": True, "hasEgrn": True, "photos": "9"}
    obj = create_object(owner, values, obj_type="private")
    publish(owner, obj["id"])
    text = str(owner.get(f"/api/public/objects/{obj['id']}").json()).lower()
    for word in ("несовершеннолет", "материнск", "ипотек", "3 собственник", "сособственник"):
        assert word not in text, word


def test_lead_requires_consent_and_valid_contact(owner):
    obj_id = _published(owner)
    res = owner.post(f"/api/public/objects/{obj_id}/leads", json={**LEAD, "consent": False})
    assert res.status_code == 400 and res.json()["error"] == "consent_required"
    res = owner.post(f"/api/public/objects/{obj_id}/leads", json={**LEAD, "contact": "12345", "name": "1"})
    assert res.status_code == 422 and set(res.json()["fields"]) == {"name", "contact"}


def test_lead_flow_and_isolation(client):
    register(client, "a@example.com")
    obj_id = _published(client)
    with TestClient(main.app) as buyer:  # покупатель без входа
        assert buyer.post(f"/api/public/objects/{obj_id}/leads", json=LEAD).status_code == 201
        assert buyer.post(f"/api/public/objects/{obj_id}/leads",
                          json={**LEAD, "contact": "@marina_k", "role": "Покупатель"}).status_code == 201
    leads = client.get("/api/leads").json()
    assert len(leads) == 2
    phone_lead = next(l for l in leads if l["role"] == "Инвестор")
    assert phone_lead["contact"] == "+7 (916) 123-45-67"
    assert phone_lead["status"] == "new" and phone_lead["source"] == "page"
    assert phone_lead["whenLabel"].startswith("сегодня")
    assert client.get("/api/objects").json()[0]["leads"] == 2

    with TestClient(main.app) as other:
        register(other, "b@example.com", "Борис")
        assert other.get("/api/leads").json() == []
        assert other.patch(f"/api/leads/{phone_lead['id']}", json={"status": "closed"}).status_code == 404

    res = client.patch(f"/api/leads/{phone_lead['id']}", json={"status": "work"})
    assert res.status_code == 200 and res.json()["status"] == "work"


def test_honeypot_and_rate_limit(owner):
    obj_id = _published(owner)
    res = owner.post(f"/api/public/objects/{obj_id}/leads", json={**LEAD, "website": "spam.example"})
    assert res.status_code == 201
    assert owner.get("/api/leads").json() == []
    codes = [owner.post(f"/api/public/objects/{obj_id}/leads", json=LEAD).status_code for _ in range(6)]
    assert codes[:5] == [201] * 5 and codes[5] == 429


def test_chat_quick_answer_without_llm(owner, monkeypatch):
    async def boom(*a, **k):
        raise AssertionError("готовый ответ не должен ходить в модель")

    monkeypatch.setattr(llm_provider, "generate_text", boom)
    obj_id = _published(owner)
    res = owner.post(f"/api/public/objects/{obj_id}/chat", json={"message": "Сколько стоит объект?"})
    assert res.json()["answeredBy"] == "quick"
    assert "18 500 000 ₽" in res.json()["answer"]


def test_chat_strips_contacts_and_rejects_invented_numbers(owner, monkeypatch):
    seen = {}

    async def fake(system, prompt, **kw):
        seen["prompt"] = prompt
        return "Потолки 3,2 метра."  # числа 3,2 нет в фактах — выдумка

    monkeypatch.setattr(llm_provider, "generate_text", fake)
    obj_id = _published(owner)
    res = owner.post(f"/api/public/objects/{obj_id}/chat",
                     json={"message": "Какие потолки? Мой телефон +7 916 123-45-67, почта ivan@mail.ru"})
    assert res.json()["answeredBy"] == "fallback"
    assert "916" not in seen["prompt"] and "ivan@mail.ru" not in seen["prompt"]

    async def honest(system, prompt, **kw):
        return "Площадь офиса 120 м²."

    monkeypatch.setattr(llm_provider, "generate_text", honest)
    res = owner.post(f"/api/public/objects/{obj_id}/chat", json={"message": "Какая площадь у офиса"})
    assert res.json() == {"answer": "Площадь офиса 120 м².", "answeredBy": "llm"}

    questions = owner.get("/api/leads/questions").json()
    assert all("916" not in q["text"] for q in questions)
    assert sum(q["count"] for q in questions) == 2


def test_chat_fallback_when_llm_down(owner, monkeypatch):
    async def down(*a, **k):
        raise llm_provider.LlmError("нет модели")

    monkeypatch.setattr(llm_provider, "generate_text", down)
    obj_id = _published(owner)
    res = owner.post(f"/api/public/objects/{obj_id}/chat", json={"message": "Есть ли кондиционер?"})
    assert res.status_code == 200 and res.json()["answeredBy"] == "fallback"


def test_views_and_dashboard(owner):
    obj_id = _published(owner)
    owner.post(f"/api/public/objects/{obj_id}/view")
    owner.post(f"/api/public/objects/{obj_id}/view")  # тот же посетитель — не считается повторно
    owner.post(f"/api/public/objects/{obj_id}/leads", json=LEAD)
    d = owner.get("/api/dashboard?period=7d").json()
    assert d["views"] == 1
    assert d["objectsInWork"] == 1 and d["objectsDelta"] == "+1"
    assert d["leadsWeek"] == 1 and d["newLeads"] == 1 and d["sourcesTotal"] == 1
    assert sum(s["share"] for s in d["sources"]) == 100
    assert sum(d["leadsByDay"]["values"]) == 1
    assert d["leadsByDay"]["values"][d["leadsByDay"]["hotIndex"]] == 1
    assert owner.get("/api/dashboard?period=1y").status_code == 422


def test_chat_routes_yield_questions_to_safe_answer(owner, monkeypatch):
    async def boom(*a, **k):
        raise AssertionError("вопрос о доходности не должен уходить в модель")

    monkeypatch.setattr(llm_provider, "generate_text", boom)
    obj_id = _published(owner)
    res = owner.post(f"/api/public/objects/{obj_id}/chat", json={"message": "Какая доходность в год, 15% будет?"}).json()
    assert res["answeredBy"] == "quick" and "не могу" in res["answer"]
