from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import app, reset_storage

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_db():
    reset_storage(seed=False)
    yield
    reset_storage(seed=False)


def test_health():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_create_and_list_subscriptions():
    today = date.today()
    payload = {
        "name": "Кинопоиск",
        "category": "кино",
        "price": 299.0,
        "billing_cycle": "monthly",
        "next_billing_date": str(today + timedelta(days=5)),
    }
    create_res = client.post("/subscriptions", json=payload)
    assert create_res.status_code == 201
    created = create_res.json()
    assert created["id"] == 1
    assert created["name"] == "Кинопоиск"

    list_res = client.get("/subscriptions")
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1


def test_filter_by_category():
    today = str(date.today())
    client.post(
        "/subscriptions",
        json={"name": "Spotify", "category": "музыка", "price": 250, "billing_cycle": "monthly", "next_billing_date": today},
    )
    client.post(
        "/subscriptions",
        json={"name": "МТС", "category": "связь", "price": 600, "billing_cycle": "monthly", "next_billing_date": today},
    )

    res = client.get("/subscriptions", params={"category": "музыка"})
    assert res.status_code == 200
    items = res.json()
    assert len(items) == 1
    assert items[0]["name"] == "Spotify"


def test_update_and_delete_subscription():
    today = str(date.today())
    created = client.post(
        "/subscriptions",
        json={"name": "Облако", "category": "облако", "price": 100, "billing_cycle": "monthly", "next_billing_date": today},
    ).json()
    sub_id = created["id"]

    patch_res = client.patch(f"/subscriptions/{sub_id}", json={"price": 150})
    assert patch_res.status_code == 200
    assert patch_res.json()["price"] == 150.0

    del_res = client.delete(f"/subscriptions/{sub_id}")
    assert del_res.status_code == 204

    not_found = client.delete(f"/subscriptions/{sub_id}")
    assert not_found.status_code == 404


def test_analytics_summary_calculation():
    today = date.today()
    # Месячная подписка через 2 дня (попадёт в ближайшие 7 дней)
    client.post(
        "/subscriptions",
        json={
            "name": "Музыка",
            "category": "музыка",
            "price": 300.0,
            "billing_cycle": "monthly",
            "next_billing_date": str(today + timedelta(days=2)),
        },
    )
    # Годовая подписка через 30 дней (не попадёт в ближайшие 7 дней)
    client.post(
        "/subscriptions",
        json={
            "name": "Антивирус",
            "category": "другое",
            "price": 1200.0,
            "billing_cycle": "yearly",
            "next_billing_date": str(today + timedelta(days=30)),
        },
    )

    res = client.get("/analytics/summary")
    assert res.status_code == 200
    data = res.json()

    assert data["total_count"] == 2
    # В месяц: 300 + 1200/12 = 400.0
    assert data["monthly_total"] == 400.0
    # В год: 300*12 + 1200 = 4800.0
    assert data["yearly_total"] == 4800.0
    assert len(data["upcoming_within_7_days"]) == 1
    assert data["upcoming_within_7_days"][0]["name"] == "Музыка"


def test_validation_error_on_negative_price():
    res = client.post(
        "/subscriptions",
        json={
            "name": "Ошибка",
            "category": "другое",
            "price": -50,
            "billing_cycle": "monthly",
            "next_billing_date": str(date.today()),
        },
    )
    assert res.status_code == 422
