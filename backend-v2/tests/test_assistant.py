"""ИИ-менеджер в кабинете: только для вошедшего владельца, видит только свои объекты,
готовые вопросы — без модели, свободные — с теми же проверками, что чат покупателя."""

from app.services import llm_provider
from conftest import create_object, publish, register


def test_assistant_requires_login(client):
    assert client.get("/api/assistant").status_code == 401
    assert client.post("/api/assistant", json={"message": "Что исправить в первую очередь?"}).status_code == 401


def test_assistant_config_and_empty_account(owner):
    cfg = owner.get("/api/assistant").json()
    assert cfg["greeting"] and len(cfg["quick"]) == 4
    res = owner.post("/api/assistant", json={"message": "Что исправить в первую очередь?"}).json()
    assert res["answeredBy"] == "quick" and "нет объектов" in res["answer"]


def test_quick_questions_answer_from_reports_without_llm(owner, monkeypatch):
    async def boom(*a, **k):
        raise AssertionError("готовые вопросы не должны ходить в модель")

    monkeypatch.setattr(llm_provider, "generate_text", boom)
    obj = create_object(owner)
    publish(owner, obj["id"])
    for q in owner.get("/api/assistant").json()["quick"]:
        res = owner.post("/api/assistant", json={"message": q}).json()
        assert res["answeredBy"] == "quick", q
        assert res["answer"], q
    # Объект с пробелами: совет называет его и обещанные баллы берёт из отчёта
    create_object(owner, {"address": "Казань, ул. Баумана, 5", "area": "60", "price": "9 000 000"})
    fix = owner.post("/api/assistant", json={"message": "что исправить в первую очередь"}).json()
    assert "Баумана" in fix["answer"] and "+" in fix["answer"]


def test_assistant_sees_only_own_objects(client, monkeypatch):
    seen = {}

    async def fake(system, prompt, **kw):
        seen["prompt"] = prompt
        return "НЕТ_ДАННЫХ"

    monkeypatch.setattr(llm_provider, "generate_text", fake)
    register(client, "a@example.com")
    create_object(client, {"address": "Москва, Тверская ул., 18", "area": "120", "price": "18 500 000"})
    client.post("/api/auth/logout")
    register(client, "b@example.com", "Борис Смирнов")
    create_object(client, {"address": "Казань, ул. Баумана, 5", "area": "60", "price": "9 000 000"})
    res = client.post("/api/assistant", json={"message": "Расскажи про мои объекты"}).json()
    assert res["answeredBy"] == "fallback"
    assert "Баумана" in seen["prompt"] and "Тверская" not in seen["prompt"]


def test_free_question_checked_like_buyer_chat(owner, monkeypatch):
    create_object(owner)
    seen = {}

    async def invented(system, prompt, **kw):
        seen["prompt"] = prompt
        return "Через 3 месяца цена вырастет на 15%."

    monkeypatch.setattr(llm_provider, "generate_text", invented)
    res = owner.post("/api/assistant", json={"message": "Как продать быстрее? Мой номер +7 916 123-45-67"}).json()
    assert res["answeredBy"] == "fallback"
    assert "916" not in seen["prompt"]

    async def down(*a, **k):
        raise llm_provider.LlmError("нет модели")

    monkeypatch.setattr(llm_provider, "generate_text", down)
    assert owner.post("/api/assistant", json={"message": "Как продать быстрее?"}).json()["answeredBy"] == "fallback"


def test_named_object_gets_report_summary_when_llm_fails(owner, monkeypatch):
    async def unknown(*a, **k):
        return "НЕТ_ДАННЫХ"

    monkeypatch.setattr(llm_provider, "generate_text", unknown)
    create_object(owner, {"address": "Казань, ул. Баумана, 5", "area": "60", "price": "9 000 000"})
    res = owner.post("/api/assistant", json={"message": "Почему низкий балл у объекта на Баумана?"}).json()
    assert res["answeredBy"] == "quick"
    assert "Баумана" in res["answer"] and "готовность" in res["answer"]
