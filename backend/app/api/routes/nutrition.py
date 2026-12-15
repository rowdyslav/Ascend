from datetime import date
from typing import Annotated

from beanie import PydanticObjectId
from beanie.odm.operators.find.comparison import In
from beanie.odm.operators.find.evaluation import RegEx
from fastapi import APIRouter, Query

from app.core.config import get_settings
from app.models import Food, FoodEntry, Meal
from app.schemas import FoodEntryIn, FoodIn, MealIn
from app.services.common import JSONValue, default_user_id, document_id, dto, get_document
from app.services.days import refresh_completion
from app.services.nutrition import add_nutrients, scale_nutrients

router = APIRouter(tags=["nutrition"])


@router.get("/foods/search")
async def search_foods(q: str = "") -> list[dict[str, JSONValue]]:
    query = Food.find(RegEx(Food.name, q, options="i")) if q else Food.find()
    return [dto(item) for item in await query.sort("+name").limit(30).to_list()]


@router.post("/foods")
async def create_food(payload: FoodIn) -> dict[str, JSONValue]:
    food = Food(**payload.model_dump())
    await food.insert()
    return dto(food)


@router.get("/meals")
async def list_meals(day_date: Annotated[date, Query(alias="date")]) -> list[dict[str, JSONValue]]:
    user_id = await default_user_id()
    meals = await Meal.find(Meal.user_id == user_id, Meal.date == day_date).sort("+meal_type").to_list()
    meal_ids = [document_id(meal) for meal in meals]
    entries_by_meal: dict[PydanticObjectId, list[FoodEntry]] = {}
    if meal_ids:
        for entry in await FoodEntry.find(In(FoodEntry.meal_id, meal_ids)).to_list():
            entries_by_meal.setdefault(entry.meal_id, []).append(entry)
    response: list[dict[str, JSONValue]] = []
    for meal in meals:
        entries = entries_by_meal.get(document_id(meal), [])
        response.append(
            {
                **dto(meal),
                "entry_count": len(entries),
                "nutrients": add_nutrients([entry.nutrients for entry in entries]).model_dump(),
            }
        )
    return response


@router.post("/meals")
async def create_meal(payload: MealIn) -> dict[str, JSONValue]:
    user_id = await default_user_id()
    existing = await Meal.find_one(
        Meal.user_id == user_id, Meal.date == payload.date, Meal.meal_type == payload.meal_type
    )
    if existing:
        return dto(existing)
    meal = Meal(user_id=user_id, **payload.model_dump())
    await meal.insert()
    return dto(meal)


@router.post("/meals/{meal_id}/entries")
async def add_entry(meal_id: str, payload: FoodEntryIn) -> dict[str, JSONValue]:
    meal = await get_document(Meal, meal_id)
    food = await get_document(Food, payload.food_id)
    entry = FoodEntry(
        meal_id=document_id(meal),
        food_id=document_id(food),
        weight_g=payload.weight_g,
        nutrients=scale_nutrients(food.per_100g, payload.weight_g),
    )
    await entry.insert()
    await refresh_completion(meal.user_id, meal.date)
    return {**dto(entry), "food": dto(food)}


@router.get("/meals/{meal_id}/entries")
async def list_entries(meal_id: str) -> list[dict[str, JSONValue]]:
    meal = await get_document(Meal, meal_id)
    entries = await FoodEntry.find(FoodEntry.meal_id == document_id(meal)).to_list()
    food_ids = list({entry.food_id for entry in entries})
    foods = {document_id(food): food for food in await Food.find(In(Food.id, food_ids)).to_list()} if food_ids else {}
    return [{**dto(entry), "food": dto(foods[entry.food_id]) if entry.food_id in foods else None} for entry in entries]


@router.get("/nutrition/daily-diary")
async def daily_diary(day_date: Annotated[date, Query(alias="date")]) -> dict[str, JSONValue]:
    """One aggregated call: day totals/goals + meals with their entries embedded."""
    user_id = await default_user_id()
    meals = await Meal.find(Meal.user_id == user_id, Meal.date == day_date).sort("+meal_type").to_list()
    meal_ids = [document_id(meal) for meal in meals]
    all_entries = await FoodEntry.find(In(FoodEntry.meal_id, meal_ids)).to_list() if meal_ids else []
    food_ids = list({entry.food_id for entry in all_entries})
    foods = {document_id(food): food for food in await Food.find(In(Food.id, food_ids)).to_list()} if food_ids else {}
    entries_by_meal: dict[PydanticObjectId, list[FoodEntry]] = {}
    for entry in all_entries:
        entries_by_meal.setdefault(entry.meal_id, []).append(entry)
    meals_out: list[dict[str, JSONValue]] = []
    for meal in meals:
        entries = entries_by_meal.get(document_id(meal), [])
        meals_out.append(
            {
                **dto(meal),
                "entries": [
                    {**dto(entry), "food": dto(foods[entry.food_id]) if entry.food_id in foods else None}
                    for entry in entries
                ],
            }
        )
    totals = add_nutrients([entry.nutrients for entry in all_entries])
    total_values: dict[str, float | None] = totals.model_dump()
    goals = get_settings().nutrition_goals
    remaining = {
        key: round(max(0, goal_value - (total_values.get(key) or 0)), 2)
        for key, goal_value in goals.items()
        if key in total_values
    }
    percent = {
        key: round(((total_values.get(key) or 0) / goal_value) * 100, 1)
        for key, goal_value in goals.items()
        if goal_value and key in total_values
    }
    return {
        "date": day_date,
        "totals": totals.model_dump(),
        "goals": goals,
        "remaining": remaining,
        "percent": percent,
        "meals": meals_out,
    }


@router.delete("/entries/{entry_id}")
async def delete_entry(entry_id: str) -> dict[str, bool]:
    entry = await get_document(FoodEntry, entry_id)
    meal = await get_document(Meal, str(entry.meal_id))
    await entry.delete()
    await refresh_completion(meal.user_id, meal.date)
    return {"deleted": True}
