from datetime import date, timedelta
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

app = FastAPI(
    title="Subscription Tracker API",
    description="API для учёта регулярных подписок и расчёта расходов в месяц и год",
    version="1.0.0",
)

# Разрешаем запросы с любых фронтендов (понадобится для ЛР №4 на GitHub Pages)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

CategoryType = Literal["музыка", "кино", "облако", "связь", "другое"]
BillingCycle = Literal["monthly", "yearly"]


class SubscriptionCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, examples=["Яндекс Плюс"])
    category: CategoryType = Field(..., examples=["музыка"])
    price: float = Field(..., gt=0, examples=[399.0])
    billing_cycle: BillingCycle = Field(default="monthly", examples=["monthly"])
    next_billing_date: date = Field(..., examples=["2026-12-23"])


class SubscriptionUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    category: Optional[CategoryType] = None
    price: Optional[float] = Field(default=None, gt=0)
    billing_cycle: Optional[BillingCycle] = None
    next_billing_date: Optional[date] = None


class Subscription(SubscriptionCreate):
    id: int


class SummaryResponse(BaseModel):
    total_count: int
    monthly_total: float
    yearly_total: float
    upcoming_within_7_days: list[Subscription]


# Простое хранилище в памяти с парой стартовых примеров для наглядности
subscriptions_db: dict[int, Subscription] = {}
next_id = 1


def reset_storage(seed: bool = True) -> None:
    global subscriptions_db, next_id
    subscriptions_db.clear()
    next_id = 1
    if seed:
        today = date.today()
        samples = [
            SubscriptionCreate(
                name="Яндекс Плюс",
                category="музыка",
                price=399.0,
                billing_cycle="monthly",
                next_billing_date=today + timedelta(days=3),
            ),
            SubscriptionCreate(
                name="Облако 200 ГБ",
                category="облако",
                price=1800.0,
                billing_cycle="yearly",
                next_billing_date=today + timedelta(days=45),
            ),
        ]
        for item in samples:
            create_subscription(item)


@app.get("/health", tags=["System"])
def health_check():
    return {"status": "ok"}


@app.get("/subscriptions", response_model=list[Subscription], tags=["Subscriptions"])
def list_subscriptions(category: Optional[CategoryType] = Query(default=None)):
    items = list(subscriptions_db.values())
    if category:
        items = [item for item in items if item.category == category]
    return sorted(items, key=lambda x: x.next_billing_date)


@app.post("/subscriptions", response_model=Subscription, status_code=201, tags=["Subscriptions"])
def create_subscription(payload: SubscriptionCreate):
    global next_id
    sub = Subscription(id=next_id, **payload.model_dump())
    subscriptions_db[next_id] = sub
    next_id += 1
    return sub


@app.patch("/subscriptions/{sub_id}", response_model=Subscription, tags=["Subscriptions"])
def update_subscription(sub_id: int, payload: SubscriptionUpdate):
    if sub_id not in subscriptions_db:
        raise HTTPException(status_code=404, detail="Подписка не найдена")

    stored = subscriptions_db[sub_id]
    updated_data = stored.model_dump()
    for key, value in payload.model_dump(exclude_unset=True).items():
        updated_data[key] = value

    updated_sub = Subscription(**updated_data)
    subscriptions_db[sub_id] = updated_sub
    return updated_sub


@app.delete("/subscriptions/{sub_id}", status_code=204, tags=["Subscriptions"])
def delete_subscription(sub_id: int):
    if sub_id not in subscriptions_db:
        raise HTTPException(status_code=404, detail="Подписка не найдена")
    del subscriptions_db[sub_id]


@app.get("/analytics/summary", response_model=SummaryResponse, tags=["Analytics"])
def get_summary():
    today = date.today()
    week_later = today + timedelta(days=7)

    monthly_total = 0.0
    yearly_total = 0.0
    upcoming: list[Subscription] = []

    for sub in subscriptions_db.values():
        if sub.billing_cycle == "monthly":
            monthly_total += sub.price
            yearly_total += sub.price * 12
        else:
            monthly_total += sub.price / 12
            yearly_total += sub.price

        if today <= sub.next_billing_date <= week_later:
            upcoming.append(sub)

    upcoming.sort(key=lambda x: x.next_billing_date)

    return SummaryResponse(
        total_count=len(subscriptions_db),
        monthly_total=round(monthly_total, 2),
        yearly_total=round(yearly_total, 2),
        upcoming_within_7_days=upcoming,
    )


reset_storage(seed=True)
