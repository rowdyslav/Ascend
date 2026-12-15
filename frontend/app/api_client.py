"""Асинхронный типизированный фасад API ASCEND поверх Uplink Consumer."""

import os
from collections.abc import Mapping

from aiohttp import ClientSession, ClientTimeout
from uplink import AiohttpClient

from app.api_routes import AscendApiRouter
from app.api_types import (
    ApiError,
    BodyMetric,
    CalendarDay,
    DailyDiary,
    DayInfo,
    DayView,
    DoseLog,
    Exercise,
    Food,
    FoodEntry,
    InjectionRotation,
    JsonValue,
    LabMarker,
    LabTest,
    MarkerHistoryEntry,
    Meal,
    MealSummary,
    NutritionAnalytics,
    ProtocolAnalytics,
    ProtocolItem,
    ProtocolSchedule,
    WeightAnalytics,
    Workout,
    WorkoutSet,
)

__all__ = ["API_URL", "ApiClient", "ApiError"]

API_URL = os.getenv("ASCEND_API_URL", "https://backend-five-swart-37.vercel.app")


def _normalize_time(payload: Mapping[str, JsonValue]) -> dict[str, JsonValue]:
    """Приводит время дозы из HH:MM к HH:MM:SS, если нужно."""
    data = dict(payload)
    moment = data.get("time")
    if isinstance(moment, str) and len(moment) == 5:
        data["time"] = f"{moment}:00"
    return data


class ApiClient:
    """Типизированный асинхронный фасад над декларативными Uplink-маршрутами."""

    def __init__(self, base_url: str = API_URL, timeout: float = 10.0) -> None:
        self.base_url = base_url.rstrip("/")
        self._session = ClientSession(
            headers={"Accept": "application/json"},
            timeout=ClientTimeout(total=timeout),
        )
        self._router = AscendApiRouter(self.base_url, AiohttpClient(self._session))

    async def close(self) -> None:
        await self._session.close()

    async def get_day_today(self) -> DayView:
        return await self._router.day_today()

    async def get_day(self, day_date: str) -> DayView:
        return await self._router.day_details(day_date=day_date)

    async def close_day(self, day_date: str, reason: str | None = None) -> DayInfo:
        return await self._router.close_day(day_date=day_date, payload={"reason": reason})

    async def list_body_metrics(self, date_from: str | None = None, date_to: str | None = None) -> list[BodyMetric]:
        return await self._router.list_metrics(from_=date_from, to=date_to)

    async def save_body_metric(self, payload: Mapping[str, JsonValue]) -> BodyMetric:
        return await self._router.save_metric(payload=payload)

    async def list_week_workouts(self, day_date: str) -> list[Workout]:
        return await self._router.week_workouts(date_=day_date)

    async def create_workout(self, day_date: str, name: str = "Тренировка") -> Workout:
        return await self._router.create_workout(payload={"date": day_date, "name": name})

    async def list_exercises(self) -> list[Exercise]:
        return await self._router.list_exercises()

    async def list_workout_sets(self, workout_id: str) -> list[WorkoutSet]:
        return await self._router.list_sets(workout_id=workout_id)

    async def create_workout_set(self, workout_id: str, payload: Mapping[str, JsonValue]) -> WorkoutSet:
        return await self._router.create_set(workout_id=workout_id, payload=payload)

    async def get_exercise_history(self, exercise_id: str) -> list[WorkoutSet]:
        return await self._router.exercise_history(exercise_id=exercise_id)

    async def get_daily_diary(self, day_date: str) -> DailyDiary:
        return await self._router.daily_diary(date_=day_date)

    async def search_foods(self, query: str = "") -> list[Food]:
        return await self._router.search_foods(q=query)

    async def create_food(self, payload: Mapping[str, JsonValue]) -> Food:
        return await self._router.create_food(payload=payload)

    async def list_meals(self, day_date: str) -> list[MealSummary]:
        return await self._router.list_meals(date_=day_date)

    async def create_meal(self, day_date: str, meal_type: str) -> Meal:
        return await self._router.create_meal(payload={"date": day_date, "meal_type": meal_type})

    async def list_meal_entries(self, meal_id: str) -> list[FoodEntry]:
        return await self._router.list_entries(meal_id=meal_id)

    async def add_meal_entry(self, meal_id: str, food_id: str, weight_g: float) -> FoodEntry:
        return await self._router.add_entry(meal_id=meal_id, payload={"food_id": food_id, "weight_g": weight_g})

    async def delete_entry(self, entry_id: str) -> dict[str, bool]:
        return await self._router.delete_entry(entry_id=entry_id)

    async def list_protocol_items(self) -> list[ProtocolItem]:
        return await self._router.list_protocol_items()

    async def create_protocol_item(self, payload: Mapping[str, JsonValue]) -> ProtocolItem:
        return await self._router.create_protocol_item(payload=payload)

    async def update_protocol_item(self, item_id: str, payload: Mapping[str, JsonValue]) -> ProtocolItem:
        return await self._router.update_protocol_item(item_id=item_id, payload=payload)

    async def get_protocol_schedule(self, item_id: str, day_date: str) -> ProtocolSchedule:
        return await self._router.protocol_schedule(item_id=item_id, date_=day_date)

    async def log_dose(self, item_id: str, payload: Mapping[str, JsonValue] | None = None) -> DoseLog:
        return await self._router.log_dose(item_id=item_id, payload=_normalize_time(payload or {}))

    async def get_protocol_item_history(self, item_id: str) -> list[DoseLog]:
        return await self._router.protocol_item_history(item_id=item_id)

    async def get_injection_rotation(self) -> InjectionRotation:
        return await self._router.injection_rotation()

    async def get_site_history(self, site: str) -> list[DoseLog]:
        return await self._router.site_history(site=site)

    async def get_calendar(self, month: str) -> list[CalendarDay]:
        return await self._router.calendar(month=month)

    async def get_weight_analytics(self, date_from: str, date_to: str) -> WeightAnalytics:
        return await self._router.weight_analytics(from_=date_from, to=date_to)

    async def get_nutrition_analytics(self, date_from: str, date_to: str) -> NutritionAnalytics:
        return await self._router.nutrition_analytics(from_=date_from, to=date_to)

    async def get_protocol_analytics(self, date_from: str, date_to: str) -> ProtocolAnalytics:
        return await self._router.protocol_analytics(from_=date_from, to=date_to)

    async def list_lab_tests(self) -> list[LabTest]:
        return await self._router.list_lab_tests()

    async def create_lab_test(self, payload: Mapping[str, JsonValue]) -> LabTest:
        return await self._router.create_lab_test(payload=payload)

    async def add_lab_marker(self, test_id: str, payload: Mapping[str, JsonValue]) -> LabMarker:
        return await self._router.add_lab_marker(test_id=test_id, payload=payload)

    async def get_marker_history(self, name: str) -> list[MarkerHistoryEntry]:
        return await self._router.marker_history(name=name)
