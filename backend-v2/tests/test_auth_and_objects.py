import base64

from fastapi.testclient import TestClient

from app import main
from conftest import OFFICE, create_object, publish, register


def test_error_format_and_401(client):
    res = client.get("/api/objects")
    assert res.status_code == 401
    body = res.json()
    assert set(body) == {"error", "message", "detail"}
    assert body["error"] == "unauthorized" and body["detail"] == body["message"]


def test_register_login_me_logout(client):
    user = register(client)
    assert user == {
        "name": "Анна Петрова", "firstName": "Анна", "initials": "АП",
        "role": "собственник", "plan": "Пилот", "email": "anna@example.com",
    }
    assert client.post("/api/auth/register", json={"name": "Анна", "email": "ANNA@example.com", "password": "password123"}).status_code == 409
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/me").status_code == 401
    bad = client.post("/api/auth/login", json={"email": "anna@example.com", "password": "wrong-password"})
    assert bad.status_code == 401 and bad.json()["error"] == "invalid_credentials"
    assert client.post("/api/auth/login", json={"email": "anna@example.com", "password": "password123"}).status_code == 200
    assert client.get("/api/me").json()["firstName"] == "Анна"


def test_draft_saves_without_validation_but_review_requires_it(owner):
    draft = create_object(owner, {"address": "Мос", "area": "abc"}, status="draft")
    assert draft["status"] == "draft"
    assert draft["leads"] is None
    assert draft["priceLabel"] == "черновик"

    res = owner.post("/api/objects", json={"type": "commercial", "values": {"area": "-5"}, "status": "review"})
    assert res.status_code == 422
    body = res.json()
    assert body["error"] == "validation"
    assert "address" in body["fields"] and "area" in body["fields"]


def test_create_list_and_property_object_shape(owner):
    obj = create_object(owner)
    assert obj["title"] == "Офис 120 м², Тверская 18"
    assert obj["shortTitle"] == "Офис, Тверская 18"
    assert obj["place"] == "Москва"
    assert obj["priceLabel"] == "18,5 млн ₽"
    assert obj["status"] == "review"
    assert obj["leads"] == 0
    assert 0 <= obj["readiness"] <= 100
    assert [o["id"] for o in owner.get("/api/objects").json()] == [obj["id"]]


def test_unknown_fields_dropped_and_form_roundtrip(owner):
    obj = create_object(owner, {**OFFICE, "hacker": "x", "floors": "5/9"})
    form = owner.get(f"/api/objects/{obj['id']}/form").json()
    assert "hacker" not in form["values"]
    assert "floors" not in form["values"]  # поле частной недвижимости, не коммерческой
    assert form["values"]["hasEgrn"] is True


def test_published_object_stays_published_on_edit(owner):
    obj = create_object(owner)
    publish(owner, obj["id"])
    res = owner.patch(f"/api/objects/{obj['id']}", json={"type": "commercial", "values": {**OFFICE, "area": "130"}, "status": "review"})
    assert res.json()["status"] == "published"
    assert owner.post(f"/api/objects/{obj['id']}/unpublish").json()["status"] == "review"


def test_publish_requires_valid_card(owner):
    draft = create_object(owner, {"address": "Москва, ул. Тверская, 18", "area": "0"}, status="draft")
    res = owner.post(f"/api/objects/{draft['id']}/publish")
    assert res.status_code == 422 and "area" in res.json()["fields"]


def test_other_user_cannot_touch_objects(client):
    register(client, "a@example.com")
    obj = create_object(client)
    with TestClient(main.app) as other:
        register(other, "b@example.com", "Борис")
        for method, path in [
            ("get", f"/api/objects/{obj['id']}"),
            ("get", f"/api/objects/{obj['id']}/form"),
            ("get", f"/api/objects/{obj['id']}/report"),
            ("post", f"/api/objects/{obj['id']}/publish"),
            ("delete", f"/api/objects/{obj['id']}"),
        ]:
            res = getattr(other, method)(path)
            assert res.status_code == 404, (method, path, res.status_code)
        res = other.patch(f"/api/objects/{obj['id']}", json={"type": "commercial", "values": OFFICE, "status": "review"})
        assert res.status_code == 404
        assert other.get("/api/objects").json() == []
    assert client.get(f"/api/objects/{obj['id']}").status_code == 200


def test_soft_delete_and_restore(owner):
    obj = create_object(owner)
    publish(owner, obj["id"])
    owner.post(f"/api/public/objects/{obj['id']}/leads",
               json={"name": "Игорь", "contact": "@igor_m", "role": "Покупатель", "consent": True})
    assert owner.delete(f"/api/objects/{obj['id']}").status_code == 204
    assert owner.get(f"/api/objects/{obj['id']}").status_code == 404
    assert owner.get(f"/api/public/objects/{obj['id']}").status_code == 404
    assert owner.get("/api/objects").json() == [] and owner.get("/api/leads").json() == []
    restored = owner.post(f"/api/objects/{obj['id']}/restore")
    assert restored.status_code == 200 and restored.json()["status"] == "published"
    assert len(owner.get("/api/leads").json()) == 1
    assert owner.post(f"/api/objects/{obj['id']}/restore").status_code == 404


def test_report_shape(owner):
    obj = create_object(owner)
    report = owner.get(f"/api/objects/{obj['id']}/report").json()
    assert report["objectId"] == obj["id"]
    assert [s["label"] for s in report["scoreBreakdown"]] == [
        "Заполненность данных", "Документы", "Фото и материалы", "Юридическая чистота", "Локация",
    ]
    assert report["readiness"] == sum(s["got"] for s in report["scoreBreakdown"]) == obj["readiness"]
    assert [t["key"] for t in report["texts"]] == ["a", "b", "c"]
    assert report["aiStatus"] == "none"
    assert report["disclaimer"]
    titles = [p["title"] for p in report["pitfalls"]]
    assert any("НДС" in t for t in titles)
    assert all(p["legalChecked"] in (False, None) for p in report["pitfalls"])
    assert report["advantages"][0]["title"] == "Выписка ЕГРН готова" or any(
        a["title"] == "Действующий арендатор" for a in report["advantages"]
    )


def test_meta_fields(client):
    fields = client.get("/api/meta/fields").json()
    assert {f["key"] for f in fields} >= {"address", "area", "price", "hasEgrn", "management"}


def test_compat_with_frontend_v2_conventions(client):
    """frontend-v2/lib/api-client.ts шлёт display_name и читает /api/auth/me — как у старого backend/."""
    res = client.post("/api/auth/register", json={"display_name": "Анна Петрова", "email": "a@example.com", "password": "password123"})
    assert res.status_code == 201 and res.json()["name"] == "Анна Петрова"
    me = client.get("/api/auth/me").json()
    assert me["display_name"] == "Анна Петрова" and me["firstName"] == "Анна" and me["email"] == "a@example.com"
    obj = create_object(client)
    assert obj["values"]["address"] == OFFICE["address"] and obj["photos"] == []


def test_new_object_cannot_skip_publish(owner):
    obj = create_object(owner, status="published")
    assert obj["status"] == "review"


JPEG = "data:image/jpeg;base64," + base64.b64encode(bytes([0xFF, 0xD8, 0xFF, 0xE0]) + b"fake-jpeg-body").decode()


def test_photos_upload_reorder_and_public(owner):
    res = owner.post("/api/objects", json={"type": "commercial", "values": OFFICE, "status": "review", "photos": [JPEG, JPEG]})
    obj = res.json()
    assert len(obj["photos"]) == 2 and obj["photos"][0].startswith("http://localhost:8001/api/photos/")
    path = obj["photos"][0].split("8001")[1]
    img = owner.get(path)
    assert img.status_code == 200 and img.headers["content-type"] == "image/jpeg"

    # оставить второе, убрать первое, добавить новое
    res = owner.patch(f"/api/objects/{obj['id']}", json={
        "type": "commercial", "values": OFFICE, "status": "review", "photos": [obj["photos"][1], JPEG],
    })
    photos = res.json()["photos"]
    assert len(photos) == 2 and photos[0] == obj["photos"][1]
    assert owner.get(path).status_code == 404

    # без поля photos фото не трогаются
    res = owner.patch(f"/api/objects/{obj['id']}", json={"type": "commercial", "values": OFFICE, "status": "review"})
    assert res.json()["photos"] == photos

    publish(owner, obj["id"])
    assert owner.get(f"/api/public/objects/{obj['id']}").json()["photos"] == photos


def test_photos_reject_non_images(owner):
    fake = "data:image/jpeg;base64," + base64.b64encode(b"<script>alert(1)</script>").decode()
    res = owner.post("/api/objects", json={"type": "commercial", "values": OFFICE, "status": "review", "photos": [fake]})
    assert res.status_code == 422 and "photos" in res.json()["fields"]
    assert owner.get("/api/objects").json() == []  # объект не создан наполовину
    res = owner.post("/api/objects", json={"type": "commercial", "values": OFFICE, "photos": ["javascript:alert(1)"]})
    assert res.status_code == 422
