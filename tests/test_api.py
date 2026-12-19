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

def test_custom_categories_crud():
    res = client.get("/categories")
    assert res.status_code == 200
    assert "Музыка" in res.json()

    add_res = client.post("/categories", json={"name": "Книги"})
    assert add_res.status_code == 201
    assert "Книги" in add_res.json()

    del_res = client.delete("/categories/Книги")
    assert del_res.status_code == 200
    assert "Книги" not in del_res.json()

def test_create_filter_and_renew_subscription():
    today = date.today()
    payload = {
        "name": "Кинопоиск",
        "category": "Кино",
        "price": 299.0,
        "billing_cycle": "monthly",
        "importance": "optional",
        "next_billing_date": str(today + timedelta(days=5)),
    }
    create_res = client.post("/subscriptions", json=payload)
    assert create_res.status_code == 201
    sub_id = create_res.json()["id"]

    assert len(client.get("/subscriptions", params={"category": "Все"}).json()) == 1
    assert len(client.get("/subscriptions", params={"category": "Кино"}).json()) == 1
    assert len(client.get("/subscriptions", params={"category": "Спорт"}).json()) == 0

    renew_res = client.post(f"/subscriptions/{sub_id}/renew")
    assert renew_res.status_code == 200
    assert renew_res.json()["next_billing_date"] > payload["next_billing_date"]

def test_analytics_essential_vs_optional():
    today = date.today()
    client.post(
        "/subscriptions",
        json={
            "name": "Связь",
            "category": "Связь",
            "price": 600.0,
            "billing_cycle": "monthly",
            "importance": "essential",
            "next_billing_date": str(today + timedelta(days=2)),
        },
    )
    client.post(
        "/subscriptions",
        json={
            "name": "Музыка",
            "category": "Музыка",
            "price": 300.0,
            "billing_cycle": "monthly",
            "importance": "optional",
            "next_billing_date": str(today + timedelta(days=15)),
        },
    )

    res = client.get("/analytics/summary")
    assert res.status_code == 200
    data = res.json()

    assert data["monthly_total"] == 900.0
    assert data["essential_monthly"] == 600.0
    assert data["optional_monthly"] == 300.0
    assert data["by_category"]["Связь"] == 600.0
    assert len(data["upcoming_within_7_days"]) == 1

def test_validation_error_on_negative_price():
    res = client.post(
        "/subscriptions",
        json={
            "name": "Ошибка",
            "category": "Другое",
            "price": -50,
            "billing_cycle": "monthly",
            "importance": "optional",
            "next_billing_date": str(date.today()),
        },
    )
    assert res.status_code == 422
