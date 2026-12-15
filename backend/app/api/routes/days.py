from datetime import UTC, date, datetime
from operator import eq

from beanie.odm.operators.find.comparison import In
from fastapi import APIRouter, HTTPException

from app.models import BodyMetric, DoseLog, FoodEntry, Meal, ProtocolItem, Workout
from app.schemas import DayCloseIn
from app.services.common import JSONValue, default_user_id, document_id, dto
from app.services.days import refresh_completion
from app.services.nutrition import add_nutrients
from app.services.protocol import item_is_due

router = APIRouter(prefix="/days", tags=["days"])


async def day_view(day_date: date) -> dict[str, JSONValue]:
    user_id = await default_user_id()
    day = await refresh_completion(user_id, day_date)
    metric = await BodyMetric.find_one(BodyMetric.user_id == user_id, BodyMetric.date == day_date)
    workouts = await Workout.find(Workout.user_id == user_id, Workout.date == day_date).to_list()
    meals = await Meal.find(Meal.user_id == user_id, Meal.date == day_date).to_list()
    meal_ids = [document_id(meal) for meal in meals]
    entries = await FoodEntry.find(In(FoodEntry.meal_id, meal_ids)).to_list() if meal_ids else []
    required = await ProtocolItem.find(ProtocolItem.user_id == user_id, eq(ProtocolItem.archived, False)).to_list()
    required = [item for item in required if item.is_required and item_is_due(item, day_date)]
    logs = await DoseLog.find(DoseLog.user_id == user_id, DoseLog.date == day_date).to_list()
    taken_item_ids = {log.item_id for log in logs if log.status == "taken"}
    return {
        "day": dto(day),
        "metric": dto(metric) if metric else None,
        "workouts": [dto(item) for item in workouts],
        "meal_count": len(meals),
        "nutrition": add_nutrients([entry.nutrients for entry in entries]).model_dump(),
        "protocol": [{**dto(item), "taken": document_id(item) in taken_item_ids} for item in required],
        "uncompleted": {
            "protocol": [item.name for item in required if document_id(item) not in taken_item_ids],
            "workout": not any(item.completed or item.is_rest_day for item in workouts),
            "nutrition": not bool(entries),
            "metrics": metric is None,
        },
    }


@router.get("/today")
async def today() -> dict[str, JSONValue]:
    return await day_view(date.today())


@router.post("/{day_date}/close")
async def close_day(day_date: date, payload: DayCloseIn) -> dict[str, JSONValue]:
    user_id = await default_user_id()
    day = await refresh_completion(user_id, day_date)
    if day.closed:
        raise HTTPException(status_code=409, detail="Day is already closed")
    day.closed = True
    day.close_reason = payload.reason
    day.updated_at = datetime.now(UTC)
    await day.save()
    return dto(day)


@router.get("/{day_date}")
async def details(day_date: date) -> dict[str, JSONValue]:
    return await day_view(day_date)
