from fastapi.testclient import TestClient

from app import db, main
from conftest import login, make_user


def test_unauthenticated_request_rejected(client):
    res = client.get("/api/auth/me")
    assert res.status_code == 401


def test_login_wrong_password_rejected(client):
    make_user(email="a@example.com", password="correctpass")
    res = client.post("/api/auth/login", json={"email": "a@example.com", "password": "wrongpass"})
    assert res.status_code == 401


def test_login_correct_password_grants_session(client):
    make_user(email="a@example.com", password="correctpass")
    login(client, "a@example.com", "correctpass")
    res = client.get("/api/auth/me")
    assert res.status_code == 200
    assert res.json()["email"] == "a@example.com"


def test_scoring_profile_not_accessible_by_other_user(client, temp_db):
    make_user(email="a@example.com", password="pass123")
    make_user(email="b@example.com", password="pass456")

    login(client, "a@example.com", "pass123")
    create_res = client.post(
        "/api/scoring-profiles",
        json={"name": "Профиль A", "weights": {}, "constraints": {}},
    )
    assert create_res.status_code == 200
    profile_id = create_res.json()["id"]

    with TestClient(main.app) as client_b:
        login(client_b, "b@example.com", "pass456")
        get_res = client_b.get("/api/scoring-profiles")
        assert all(p["id"] != profile_id for p in get_res.json())

        update_res = client_b.put(
            f"/api/scoring-profiles/{profile_id}",
            json={"name": "Хакнуто", "weights": {}, "constraints": {}},
        )
        assert update_res.status_code == 404

        delete_res = client_b.delete(f"/api/scoring-profiles/{profile_id}")
        assert delete_res.status_code == 404

    # Профиль пользователя A должен остаться нетронутым.
    profile = db.get_scoring_profile(profile_id, user_id=db.get_user_by_email("a@example.com")["id"])
    assert profile["name"] == "Профиль A"


def test_comparison_not_accessible_by_other_user(client, temp_db):
    user_a = make_user(email="a@example.com", password="pass123")
    make_user(email="b@example.com", password="pass456")

    # Вставляем сравнение прямо через db — минуя POST /api/comparisons, который бы
    # реально запустил фоновый анализ (сетевые вызовы), не нужные для теста контроля
    # доступа.
    comparison_id = db.create_comparison(
        user_id=user_a,
        profile_id=None,
        business_type="coffee",
        custom_business_label=None,
        radius_m=500,
        rentable_area_m2=None,
        has_renovation=False,
        rent_override_per_m2=None,
        points=[{"lat": 55.75, "lng": 37.61, "label": "Точка 1"}],
    )

    login(client, "a@example.com", "pass123")
    own_res = client.get(f"/api/comparisons/{comparison_id}")
    assert own_res.status_code == 200

    with TestClient(main.app) as client_b:
        login(client_b, "b@example.com", "pass456")
        other_res = client_b.get(f"/api/comparisons/{comparison_id}")
        assert other_res.status_code == 404

        cancel_res = client_b.post(f"/api/comparisons/{comparison_id}/cancel")
        assert cancel_res.status_code == 404


def test_comparison_creation_blocked_when_active_comparison_exists(client, temp_db):
    user_a = make_user(email="a@example.com", password="pass123")
    db.create_comparison(
        user_id=user_a,
        profile_id=None,
        business_type="coffee",
        custom_business_label=None,
        radius_m=500,
        rentable_area_m2=None,
        has_renovation=False,
        rent_override_per_m2=None,
        points=[{"lat": 55.75, "lng": 37.61, "label": "Точка 1"}],
        # create_comparison всегда ставит status='queued' — уже активное сравнение.
    )

    login(client, "a@example.com", "pass123")
    res = client.post(
        "/api/comparisons",
        json={
            "business_type": "coffee",
            "radius_m": 500,
            "points": [{"lat": 55.76, "lng": 37.62, "label": "Точка 2"}],
        },
    )
    assert res.status_code == 409
