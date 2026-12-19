import calendar
from datetime import date, timedelta
from pathlib import Path
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

app = FastAPI(
    title="Subscription Tracker API",
    description="API для учёта регулярных подписок, календаря списаний и аналитики расходов",
    version="1.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

BillingCycle = Literal["weekly", "biweekly", "monthly", "yearly"]
ImportanceType = Literal["essential", "optional"]

DEFAULT_CATEGORIES = [
    "Музыка",
    "Кино",
    "Облако",
    "Связь",
    "Здоровье",
    "Развлечения",
    "Обучение",
    "Питание",
    "Спорт",
    "Другое",
]

class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=40, examples=["Книги"])

class SubscriptionCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, examples=["Яндекс Плюс"])
    category: str = Field(..., min_length=1, max_length=40, examples=["Музыка"])
    price: float = Field(..., gt=0, examples=[399.0])
    billing_cycle: BillingCycle = Field(default="monthly", examples=["monthly"])
    importance: ImportanceType = Field(default="essential", examples=["essential"])
    next_billing_date: date = Field(..., examples=["2026-12-23"])

class SubscriptionUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    category: Optional[str] = Field(default=None, min_length=1, max_length=40)
    price: Optional[float] = Field(default=None, gt=0)
    billing_cycle: Optional[BillingCycle] = None
    importance: Optional[ImportanceType] = None
    next_billing_date: Optional[date] = None

class Subscription(SubscriptionCreate):
    id: int

class SummaryResponse(BaseModel):
    total_count: int
    monthly_total: float
    yearly_total: float
    essential_monthly: float
    optional_monthly: float
    by_category: dict[str, float]
    upcoming_within_7_days: list[Subscription]

categories_db: list[str] = []
subscriptions_db: dict[int, Subscription] = {}
next_id = 1

def add_period(base_date: date, cycle: BillingCycle) -> date:
    if cycle == "weekly":
        return base_date + timedelta(days=7)
    if cycle == "biweekly":
        return base_date + timedelta(days=14)
    if cycle == "yearly":
        target_year = base_date.year + 1
        max_day = calendar.monthrange(target_year, base_date.month)[1]
        return base_date.replace(year=target_year, day=min(base_date.day, max_day))
    month = base_date.month + 1
    year = base_date.year
    if month > 12:
        month = 1
        year += 1
    max_day = calendar.monthrange(year, month)[1]
    return base_date.replace(year=year, month=month, day=min(base_date.day, max_day))

def reset_storage(seed: bool = True) -> None:
    global subscriptions_db, next_id, categories_db
    subscriptions_db.clear()
    next_id = 1
    categories_db = list(DEFAULT_CATEGORIES)

    if seed:
        today = date.today()
        samples = [
            SubscriptionCreate(
                name="Яндекс Плюс",
                category="Музыка",
                price=399.0,
                billing_cycle="monthly",
                importance="optional",
                next_billing_date=today + timedelta(days=2),
            ),
            SubscriptionCreate(
                name="Мобильная связь",
                category="Связь",
                price=650.0,
                billing_cycle="monthly",
                importance="essential",
                next_billing_date=today + timedelta(days=5),
            ),
            SubscriptionCreate(
                name="Облако 200 ГБ",
                category="Облако",
                price=1800.0,
                billing_cycle="yearly",
                importance="essential",
                next_billing_date=today + timedelta(days=14),
            ),
            SubscriptionCreate(
                name="Онлайн-кинотеатр",
                category="Кино",
                price=299.0,
                billing_cycle="monthly",
                importance="optional",
                next_billing_date=today + timedelta(days=19),
            ),
            SubscriptionCreate(
                name="Фитнес-клуб",
                category="Спорт",
                price=2400.0,
                billing_cycle="monthly",
                importance="essential",
                next_billing_date=today + timedelta(days=25),
            ),
        ]
        for item in samples:
            create_subscription(item)

@app.get("/", include_in_schema=False)
def serve_frontend():
    index_file = Path(__file__).parent / "static" / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return {"message": "Subscription Tracker API is running. Open /docs for Swagger UI."}

@app.get("/health", tags=["System"])
def health_check():
    return {"status": "ok"}

@app.get("/categories", response_model=list[str], tags=["Categories"])
def list_categories():
    return categories_db

@app.post("/categories", response_model=list[str], status_code=201, tags=["Categories"])
def create_category(payload: CategoryCreate):
    clean_name = payload.name.strip()
    if not clean_name:
        raise HTTPException(status_code=422, detail="Название категории не может быть пустым")
    if any(c.lower() == clean_name.lower() for c in categories_db):
        raise HTTPException(status_code=400, detail="Такая категория уже существует")
    categories_db.append(clean_name)
    return categories_db

@app.delete("/categories/{category_name}", response_model=list[str], tags=["Categories"])
def delete_category(category_name: str):
    if category_name == "Другое":
        raise HTTPException(status_code=400, detail="Категорию «Другое» нельзя удалить")
    matched = next((c for c in categories_db if c.lower() == category_name.lower()), None)
    if not matched:
        raise HTTPException(status_code=404, detail="Категория не найдена")
    categories_db.remove(matched)
    for sub_id, sub in list(subscriptions_db.items()):
        if sub.category.lower() == matched.lower():
            data = sub.model_dump()
            data["category"] = "Другое"
            subscriptions_db[sub_id] = Subscription(**data)
    return categories_db

@app.get("/subscriptions", response_model=list[Subscription], tags=["Subscriptions"])
def list_subscriptions(
    category: Optional[str] = Query(default=None),
    importance: Optional[ImportanceType] = Query(default=None),
):
    items = list(subscriptions_db.values())
    if category and category.lower() != "все":
        items = [item for item in items if item.category.lower() == category.lower()]
    if importance:
        items = [item for item in items if item.importance == importance]
    return sorted(items, key=lambda x: x.next_billing_date)

@app.post("/subscriptions", response_model=Subscription, status_code=201, tags=["Subscriptions"])
def create_subscription(payload: SubscriptionCreate):
    global next_id
    clean_cat = payload.category.strip()
    if not any(c.lower() == clean_cat.lower() for c in categories_db):
        categories_db.append(clean_cat)
    data = payload.model_dump()
    data["category"] = clean_cat
    sub = Subscription(id=next_id, **data)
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

@app.post("/subscriptions/{sub_id}/renew", response_model=Subscription, tags=["Subscriptions"])
def renew_subscription(sub_id: int):
    if sub_id not in subscriptions_db:
        raise HTTPException(status_code=404, detail="Подписка не найдена")
    stored = subscriptions_db[sub_id]
    data = stored.model_dump()
    data["next_billing_date"] = add_period(stored.next_billing_date, stored.billing_cycle)
    updated_sub = Subscription(**data)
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
    essential_monthly = 0.0
    optional_monthly = 0.0
    by_category: dict[str, float] = {}
    upcoming: list[Subscription] = []

        for sub in subscriptions_db.values():
        if sub.billing_cycle == "weekly":
            m_price = sub.price * (52 / 12)
            y_price = sub.price * 52
        elif sub.billing_cycle == "biweekly":
            m_price = sub.price * (26 / 12)
            y_price = sub.price * 26
        elif sub.billing_cycle == "yearly":
            m_price = sub.price / 12
            y_price = sub.price
        else:
            m_price = sub.price
            y_price = sub.price * 12
            monthly_total += m_price
        yearly_total += y_price
        if sub.importance == "essential":
            essential_monthly += m_price
        else:
            optional_monthly += m_price


        by_category[sub.category] = round(by_category.get(sub.category, 0.0) + m_price, 2)
        if today <= sub.next_billing_date <= week_later:
            upcoming.append(sub)

    upcoming.sort(key=lambda x: x.next_billing_date)

    return SummaryResponse(
        total_count=len(subscriptions_db),
        monthly_total=round(monthly_total, 2),
        yearly_total=round(yearly_total, 2),
        essential_monthly=round(essential_monthly, 2),
        optional_monthly=round(optional_monthly, 2),
        by_category=by_category,
        upcoming_within_7_days=upcoming,
    )

reset_storage(seed=True)
