"""Декларативные маршруты Sensei для всех эндпоинтов API ASCEND."""

from collections.abc import Mapping
from typing import Annotated, TypeGuard

from httpx import Client
from sensei import Args, Body, Manager, Path, Query  # pyright: ignore[reportMissingTypeStubs]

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
from app.sensei_adapter import AscendRouter, JsonContainer


def _prepare_request(args: Args) -> Args:
    args.headers.setdefault("Accept", "application/json")
    return args


def _finalize_json(payload: JsonContainer) -> JsonContainer:
    return payload


class AscendApiRouter(AscendRouter):
    """Реестр синхронных Sensei-маршрутов одного base_url."""

    def __init__(self, base_url: str, client: Client) -> None:
        super().__init__(
            base_url,
            manager=Manager(sync_client=client),
            prepare_args=_prepare_request,
            finalize_json=_finalize_json,
        )
        self._register_days()
        self._register_body_metrics()
        self._register_workouts()
        self._register_nutrition()
        self._register_protocol()
        self._register_analytics()
        self._register_lab()

    def _register_days(self) -> None:
        @self.get("/days/today")
        def day_today() -> DayView:
            """Сводка текущего дня."""
            raise NotImplementedError

        @self.get("/days/{day_date}")
        def day_details(day_date: Annotated[str, Path()]) -> DayView:
            """Сводка дня по дате YYYY-MM-DD."""
            raise NotImplementedError

        @self.post("/days/{day_date}/close")
        def close_day(
            day_date: Annotated[str, Path()],
            payload: Annotated[Mapping[str, JsonValue], Body(embed=False)],
        ) -> DayInfo:
            """Закрытие дня с необязательной причиной."""
            raise NotImplementedError

        @close_day.prepare
        def _prepare_close_day(args: Args) -> Args:
            raw: object = vars(args)["json_"]
            if _is_mapping(raw):
                raw.setdefault("reason", None)
            return args

        self.day_today = day_today
        self.day_details = day_details
        self.close_day = close_day

    def _register_body_metrics(self) -> None:
        @self.get("/body-metrics")
        def list_metrics(
            from_: Annotated[str | None, Query(alias="from")] = None,
            to: Annotated[str | None, Query()] = None,
        ) -> list[BodyMetric]:
            """Метрики тела за период."""
            raise NotImplementedError

        @self.post("/body-metrics")
        def save_metric(payload: Annotated[Mapping[str, JsonValue], Body(embed=False)]) -> BodyMetric:
            """Создание или обновление метрик за дату."""
            raise NotImplementedError

        self.list_metrics = list_metrics
        self.save_metric = save_metric

    def _register_workouts(self) -> None:
        @self.get("/workouts/week")
        def week_workouts(date_: Annotated[str, Query(alias="date")]) -> list[Workout]:
            """Тренировки недели, содержащей дату."""
            raise NotImplementedError

        @self.post("/workouts")
        def create_workout(payload: Annotated[Mapping[str, JsonValue], Body(embed=False)]) -> Workout:
            """Создание тренировки."""
            raise NotImplementedError

        @self.get("/exercises")
        def list_exercises() -> list[Exercise]:
            """Справочник упражнений."""
            raise NotImplementedError

        @self.get("/workouts/{workout_id}/sets")
        def list_sets(workout_id: Annotated[str, Path()]) -> list[WorkoutSet]:
            """Подходы тренировки."""
            raise NotImplementedError

        @self.post("/workouts/{workout_id}/sets")
        def create_set(
            workout_id: Annotated[str, Path()],
            payload: Annotated[Mapping[str, JsonValue], Body(embed=False)],
        ) -> WorkoutSet:
            """Добавление подхода к тренировке."""
            raise NotImplementedError

        @self.get("/exercises/{exercise_id}/history")
        def exercise_history(exercise_id: Annotated[str, Path()]) -> list[WorkoutSet]:
            """История подходов по упражнению."""
            raise NotImplementedError

        self.week_workouts = week_workouts
        self.create_workout = create_workout
        self.list_exercises = list_exercises
        self.list_sets = list_sets
        self.create_set = create_set
        self.exercise_history = exercise_history

    def _register_nutrition(self) -> None:
        @self.get("/nutrition/daily-diary")
        def daily_diary(date_: Annotated[str, Query(alias="date")]) -> DailyDiary:
            """Агрегированный дневник питания за день."""
            raise NotImplementedError

        @self.get("/foods/search")
        def search_foods(q: Annotated[str, Query()] = "") -> list[Food]:
            """Поиск продуктов по названию."""
            raise NotImplementedError

        @self.post("/foods")
        def create_food(payload: Annotated[Mapping[str, JsonValue], Body(embed=False)]) -> Food:
            """Создание продукта."""
            raise NotImplementedError

        @self.get("/meals")
        def list_meals(date_: Annotated[str, Query(alias="date")]) -> list[MealSummary]:
            """Приёмы пищи за дату."""
            raise NotImplementedError

        @self.post("/meals")
        def create_meal(payload: Annotated[Mapping[str, JsonValue], Body(embed=False)]) -> Meal:
            """Создание приёма пищи."""
            raise NotImplementedError

        @self.get("/meals/{meal_id}/entries")
        def list_entries(meal_id: Annotated[str, Path()]) -> list[FoodEntry]:
            """Записи продуктов в приёме пищи."""
            raise NotImplementedError

        @self.post("/meals/{meal_id}/entries")
        def add_entry(
            meal_id: Annotated[str, Path()],
            payload: Annotated[Mapping[str, JsonValue], Body(embed=False)],
        ) -> FoodEntry:
            """Добавление продукта в приём пищи."""
            raise NotImplementedError

        @self.delete("/entries/{entry_id}")
        def delete_entry(entry_id: Annotated[str, Path()]) -> dict[str, bool]:
            """Удаление записи питания."""
            raise NotImplementedError

        self.daily_diary = daily_diary
        self.search_foods = search_foods
        self.create_food = create_food
        self.list_meals = list_meals
        self.create_meal = create_meal
        self.list_entries = list_entries
        self.add_entry = add_entry
        self.delete_entry = delete_entry

    def _register_protocol(self) -> None:
        @self.get("/protocol/items")
        def list_protocol_items() -> list[ProtocolItem]:
            """Активные элементы протокола."""
            raise NotImplementedError

        @self.post("/protocol/items")
        def create_protocol_item(payload: Annotated[Mapping[str, JsonValue], Body(embed=False)]) -> ProtocolItem:
            """Создание элемента протокола."""
            raise NotImplementedError

        @self.put("/protocol/items/{item_id}")
        def update_protocol_item(
            item_id: Annotated[str, Path()],
            payload: Annotated[Mapping[str, JsonValue], Body(embed=False)],
        ) -> ProtocolItem:
            """Обновление элемента протокола."""
            raise NotImplementedError

        @self.get("/protocol/items/{item_id}/schedule")
        def protocol_schedule(
            item_id: Annotated[str, Path()],
            date_: Annotated[str, Query(alias="date")],
        ) -> ProtocolSchedule:
            """Расписание и отметки элемента на дату."""
            raise NotImplementedError

        @self.post("/protocol/items/{item_id}/log")
        def log_dose(
            item_id: Annotated[str, Path()],
            payload: Annotated[Mapping[str, JsonValue], Body(embed=False)],
        ) -> DoseLog:
            """Отметка приёма препарата."""
            raise NotImplementedError

        @log_dose.prepare
        def _prepare_dose_log(args: Args) -> Args:
            raw: object = vars(args)["json_"]
            if _is_mapping(raw):
                moment = raw.get("time")
                if isinstance(moment, str) and len(moment) == 5:
                    raw["time"] = f"{moment}:00"
            return args

        @self.get("/protocol/items/{item_id}/history")
        def protocol_item_history(item_id: Annotated[str, Path()]) -> list[DoseLog]:
            """История приёмов элемента протокола."""
            raise NotImplementedError

        @self.get("/protocol/rotation")
        def injection_rotation() -> InjectionRotation:
            """Карта ротации инъекций."""
            raise NotImplementedError

        @self.get("/protocol/sites/{site}/history")
        def site_history(site: Annotated[str, Path()]) -> list[DoseLog]:
            """История инъекций в зону."""
            raise NotImplementedError

        self.list_protocol_items = list_protocol_items
        self.create_protocol_item = create_protocol_item
        self.update_protocol_item = update_protocol_item
        self.protocol_schedule = protocol_schedule
        self.log_dose = log_dose
        self.protocol_item_history = protocol_item_history
        self.injection_rotation = injection_rotation
        self.site_history = site_history

    def _register_analytics(self) -> None:
        @self.get("/analytics/calendar")
        def calendar(month: Annotated[str, Query()]) -> list[CalendarDay]:
            """Календарь дней за месяц YYYY-MM."""
            raise NotImplementedError

        @self.get("/analytics/weight")
        def weight_analytics(
            from_: Annotated[str, Query(alias="from")],
            to: Annotated[str, Query()],
        ) -> WeightAnalytics:
            """Динамика веса и скользящие средние."""
            raise NotImplementedError

        @self.get("/analytics/nutrition")
        def nutrition_analytics(
            from_: Annotated[str, Query(alias="from")],
            to: Annotated[str, Query()],
        ) -> NutritionAnalytics:
            """Аналитика питания за период."""
            raise NotImplementedError

        @self.get("/analytics/protocol")
        def protocol_analytics(
            from_: Annotated[str, Query(alias="from")],
            to: Annotated[str, Query()],
        ) -> ProtocolAnalytics:
            """Выполнение протокола за период."""
            raise NotImplementedError

        self.calendar = calendar
        self.weight_analytics = weight_analytics
        self.nutrition_analytics = nutrition_analytics
        self.protocol_analytics = protocol_analytics

    def _register_lab(self) -> None:
        @self.get("/lab/tests")
        def list_lab_tests() -> list[LabTest]:
            """Список анализов с маркерами."""
            raise NotImplementedError

        @self.post("/lab/tests")
        def create_lab_test(payload: Annotated[Mapping[str, JsonValue], Body(embed=False)]) -> LabTest:
            """Создание анализа."""
            raise NotImplementedError

        @self.post("/lab/tests/{test_id}/markers")
        def add_lab_marker(
            test_id: Annotated[str, Path()],
            payload: Annotated[Mapping[str, JsonValue], Body(embed=False)],
        ) -> LabMarker:
            """Добавление маркера к анализу."""
            raise NotImplementedError

        @self.get("/lab/markers/history")
        def marker_history(name: Annotated[str, Query()]) -> list[MarkerHistoryEntry]:
            """История значений маркера."""
            raise NotImplementedError

        self.list_lab_tests = list_lab_tests
        self.create_lab_test = create_lab_test
        self.add_lab_marker = add_lab_marker
        self.marker_history = marker_history


def _is_mapping(value: object) -> TypeGuard[dict[str, object]]:
    return isinstance(value, dict)
