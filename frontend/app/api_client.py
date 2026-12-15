"""Синхронный декларативный клиент API ASCEND на Sensei."""

import os
from collections.abc import Mapping

from httpx import Client

from app.api_routes import AscendApiRouter
from app.api_types import (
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
from app.sensei_adapter import ApiError

__all__ = ["API_URL", "ApiClient", "ApiError"]

# Static GitHub Pages build runs in the browser (Pyodide) where env vars don't
# exist, so the production API URL is the default. Local dev overrides it:
#   ASCEND_API_URL=http://localhost:8000 flet run --web app/main.py
# Docker Compose sets http://api:8000 automatically.
API_URL = os.getenv("ASCEND_API_URL", "https://backend-five-swart-37.vercel.app")


class ApiClient:
    """Типизированный фасад над декларативными Sensei-маршрутами."""

    def __init__(self, base_url: str = API_URL, timeout: float = 10.0) -> None:
        self.base_url = base_url.rstrip("/")
        self._client = Client(base_url=self.base_url, timeout=timeout)
        self._router = AscendApiRouter(self.base_url, self._client)

    def close(self) -> None:
        self._client.close()

    def get_day_today(self) -> DayView:
        return self._router.day_today()

    def get_day(self, day_date: str) -> DayView:
        return self._router.day_details(day_date=day_date)

    def close_day(self, day_date: str, reason: str | None = None) -> DayInfo:
        return self._router.close_day(day_date=day_date, payload={"reason": reason})

    def list_body_metrics(self, date_from: str | None = None, date_to: str | None = None) -> list[BodyMetric]:
        return self._router.list_metrics(from_=date_from, to=date_to)

    def save_body_metric(self, payload: Mapping[str, JsonValue]) -> BodyMetric:
        return self._router.save_metric(payload=payload)

    def list_week_workouts(self, day_date: str) -> list[Workout]:
        return self._router.week_workouts(date_=day_date)

    def create_workout(self, day_date: str, name: str = "Тренировка") -> Workout:
        return self._router.create_workout(payload={"date": day_date, "name": name})

    def list_exercises(self) -> list[Exercise]:
        return self._router.list_exercises()

    def list_workout_sets(self, workout_id: str) -> list[WorkoutSet]:
        return self._router.list_sets(workout_id=workout_id)

    def create_workout_set(self, workout_id: str, payload: Mapping[str, JsonValue]) -> WorkoutSet:
        return self._router.create_set(workout_id=workout_id, payload=payload)

    def get_exercise_history(self, exercise_id: str) -> list[WorkoutSet]:
        return self._router.exercise_history(exercise_id=exercise_id)

    def get_daily_diary(self, day_date: str) -> DailyDiary:
        return self._router.daily_diary(date_=day_date)

    def search_foods(self, query: str = "") -> list[Food]:
        return self._router.search_foods(q=query)

    def create_food(self, payload: Mapping[str, JsonValue]) -> Food:
        return self._router.create_food(payload=payload)

    def list_meals(self, day_date: str) -> list[MealSummary]:
        return self._router.list_meals(date_=day_date)

    def create_meal(self, day_date: str, meal_type: str) -> Meal:
        return self._router.create_meal(payload={"date": day_date, "meal_type": meal_type})

    def list_meal_entries(self, meal_id: str) -> list[FoodEntry]:
        return self._router.list_entries(meal_id=meal_id)

    def add_meal_entry(self, meal_id: str, food_id: str, weight_g: float) -> FoodEntry:
        return self._router.add_entry(meal_id=meal_id, payload={"food_id": food_id, "weight_g": weight_g})

    def delete_entry(self, entry_id: str) -> dict[str, bool]:
        return self._router.delete_entry(entry_id=entry_id)

    def list_protocol_items(self) -> list[ProtocolItem]:
        return self._router.list_protocol_items()

    def create_protocol_item(self, payload: Mapping[str, JsonValue]) -> ProtocolItem:
        return self._router.create_protocol_item(payload=payload)

    def update_protocol_item(self, item_id: str, payload: Mapping[str, JsonValue]) -> ProtocolItem:
        return self._router.update_protocol_item(item_id=item_id, payload=payload)

    def get_protocol_schedule(self, item_id: str, day_date: str) -> ProtocolSchedule:
        return self._router.protocol_schedule(item_id=item_id, date_=day_date)

    def log_dose(self, item_id: str, payload: Mapping[str, JsonValue] | None = None) -> DoseLog:
        return self._router.log_dose(item_id=item_id, payload=payload or {})

    def get_protocol_item_history(self, item_id: str) -> list[DoseLog]:
        return self._router.protocol_item_history(item_id=item_id)

    def get_injection_rotation(self) -> InjectionRotation:
        return self._router.injection_rotation()

    def get_site_history(self, site: str) -> list[DoseLog]:
        return self._router.site_history(site=site)

    def get_calendar(self, month: str) -> list[CalendarDay]:
        return self._router.calendar(month=month)

    def get_weight_analytics(self, date_from: str, date_to: str) -> WeightAnalytics:
        return self._router.weight_analytics(from_=date_from, to=date_to)

    def get_nutrition_analytics(self, date_from: str, date_to: str) -> NutritionAnalytics:
        return self._router.nutrition_analytics(from_=date_from, to=date_to)

    def get_protocol_analytics(self, date_from: str, date_to: str) -> ProtocolAnalytics:
        return self._router.protocol_analytics(from_=date_from, to=date_to)

    def list_lab_tests(self) -> list[LabTest]:
        return self._router.list_lab_tests()

    def create_lab_test(self, payload: Mapping[str, JsonValue]) -> LabTest:
        return self._router.create_lab_test(payload=payload)

    def add_lab_marker(self, test_id: str, payload: Mapping[str, JsonValue]) -> LabMarker:
        return self._router.add_lab_marker(test_id=test_id, payload=payload)

    def get_marker_history(self, name: str) -> list[MarkerHistoryEntry]:
        return self._router.marker_history(name=name)
