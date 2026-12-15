from collections import defaultdict
from datetime import date
from operator import eq
from typing import Annotated

from beanie.odm.operators.find.comparison import In
from fastapi import APIRouter, HTTPException, Query

from app.core.config import get_settings
from app.models import BodyMetric, Day, DoseLog, FoodEntry, LabTest, Meal, ProtocolItem
from app.services.common import JSONValue, default_user_id, document_id, dto
from app.services.nutrition import add_nutrients
from app.services.protocol import expected_doses_for

router = APIRouter(prefix="/analytics", tags=["analytics"])

DECEMBER = 12
FULL_COMPLETION_PCT = 100
LOW_STOCK_THRESHOLD = 7


@router.get("/calendar")
async def calendar(month: Annotated[str, Query(description="YYYY-MM")]) -> list[dict[str, JSONValue]]:
    user_id = await default_user_id()
    try:
        first = date.fromisoformat(month + "-01")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="month must be in YYYY-MM format") from exc
    is_december = first.month == DECEMBER
    next_month = date(first.year + (1 if is_december else 0), 1 if is_december else first.month + 1, 1)
    days = await Day.find(Day.user_id == user_id, Day.date >= first, Day.date < next_month).to_list()
    labs = await LabTest.find(LabTest.user_id == user_id, LabTest.date >= first, LabTest.date < next_month).to_list()
    lab_dates = {item.date for item in labs}
    response: list[dict[str, JSONValue]] = []
    for day_item in days:
        color = "#374151"
        if day_item.closed and day_item.completion_pct >= FULL_COMPLETION_PCT:
            color = "#10B981"
        elif day_item.completion_pct > 0:
            color = "#F59E0B"
        if day_item.closed and day_item.completion_pct < FULL_COMPLETION_PCT:
            color = "#EF4444"
        if day_item.date in lab_dates:
            color = "#A78BFA"
        response.append({**dto(day_item), "color": color, "has_lab": day_item.date in lab_dates})
    return response


@router.get("/weight")
async def weight(
    from_: Annotated[date, Query(alias="from")],
    to: Annotated[date, Query()],
) -> dict[str, JSONValue]:
    user_id = await default_user_id()
    values = (
        await BodyMetric.find(BodyMetric.user_id == user_id, BodyMetric.date >= from_, BodyMetric.date <= to)
        .sort("+date")
        .to_list()
    )
    points: list[dict[str, JSONValue]] = [{"date": item.date, "weight_kg": item.weight_kg} for item in values]

    def average(period: int) -> list[dict[str, JSONValue]]:
        return [
            {
                "date": values[index].date,
                "value": round(
                    sum(item.weight_kg for item in values[max(0, index - period + 1) : index + 1])
                    / min(index + 1, period),
                    2,
                ),
            }
            for index in range(len(values))
        ]

    delta = round(values[-1].weight_kg - values[0].weight_kg, 2) if len(values) > 1 else 0
    return {"points": points, "ma7": average(7), "ma30": average(30), "delta": delta}


@router.get("/nutrition")
async def nutrition(
    from_: Annotated[date, Query(alias="from")],
    to: Annotated[date, Query()],
) -> dict[str, JSONValue]:
    user_id = await default_user_id()
    meals = await Meal.find(Meal.user_id == user_id, Meal.date >= from_, Meal.date <= to).to_list()
    date_by_meal = {document_id(meal): meal.date for meal in meals}
    entries = await FoodEntry.find(In(FoodEntry.meal_id, list(date_by_meal))).to_list() if date_by_meal else []
    daily: dict[date, list[FoodEntry]] = defaultdict(list)
    for entry in entries:
        daily[date_by_meal[entry.meal_id]].append(entry)
    daily_totals = [
        (day_date, add_nutrients([entry.nutrients for entry in day_entries]))
        for day_date, day_entries in sorted(daily.items())
    ]
    summaries: list[dict[str, JSONValue]] = [
        {"date": day_date, **totals.model_dump()} for day_date, totals in daily_totals
    ]
    macro_values = {
        "kcal": [totals.kcal for _, totals in daily_totals],
        "protein_g": [totals.protein_g for _, totals in daily_totals],
        "fat_g": [totals.fat_g for _, totals in daily_totals],
        "carbs_g": [totals.carbs_g for _, totals in daily_totals],
    }
    averages = {key: round(sum(values) / len(values), 2) if values else 0 for key, values in macro_values.items()}
    goal = get_settings().nutrition_goals["kcal"]
    return {
        "daily": summaries,
        "averages": averages,
        "over_calorie_days": [day_date for day_date, totals in daily_totals if totals.kcal > goal],
    }


@router.get("/protocol")
async def protocol(
    from_: Annotated[date, Query(alias="from")],
    to: Annotated[date, Query()],
) -> dict[str, JSONValue]:
    user_id = await default_user_id()
    items = await ProtocolItem.find(ProtocolItem.user_id == user_id, eq(ProtocolItem.archived, False)).to_list()
    logs = await DoseLog.find(DoseLog.user_id == user_id, DoseLog.date >= from_, DoseLog.date <= to).to_list()
    expected = sum(expected_doses_for(item, from_, to) for item in items)
    taken = len({(log.item_id, log.date) for log in logs if log.status == "taken"})
    misses: list[dict[str, str | int]] = []
    for item in items:
        expected_item = expected_doses_for(item, from_, to)
        actual = len({log.date for log in logs if log.item_id == item.id and log.status == "taken"})
        if expected_item > actual:
            misses.append({"item": item.name, "missed": expected_item - actual})
    stock_warnings: list[dict[str, JSONValue]] = [
        {"name": item.name, "stock_remaining": item.stock_remaining}
        for item in items
        if item.stock_remaining is not None and item.stock_remaining <= LOW_STOCK_THRESHOLD
    ]
    return {
        "completion_pct": round(taken / expected * 100, 1) if expected else 100,
        "top_missed": sorted(misses, key=lambda value: value["missed"], reverse=True),
        "stock_warnings": stock_warnings,
    }
