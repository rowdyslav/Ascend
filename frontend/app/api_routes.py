"""Декларативные асинхронные маршруты Uplink для всех эндпоинтов API ASCEND."""

import json as _json
from collections.abc import Mapping
from types import TracebackType

import aiohttp
from uplink import (
    AiohttpClient,
    Body,
    Consumer,
    Path,
    Query,
    delete,
    error_handler,
    get,
    headers,
    json,
    post,
    put,
    response_handler,
    returns,
)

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
from app.utils.logger import logger


def _error_detail(status: int, text: str) -> tuple[str, JsonValue]:
    fallback = text or f"Ошибка API ({status})"
    if not text:
        return fallback, None
    try:
        payload: object = _json.loads(text)
    except ValueError:
        return fallback, None
    if not isinstance(payload, dict):
        return (str(payload) if payload else fallback), None
    detail = payload.get("detail")
    if isinstance(detail, dict):
        message = detail.get("message")
        return (str(message) if message is not None else str(detail)), detail
    if isinstance(detail, list):
        messages = [str(entry["msg"]) for entry in detail if isinstance(entry, dict) and "msg" in entry]
        return ("; ".join(messages) if messages else str(detail)), detail
    return (str(detail) if detail is not None else fallback), detail


@response_handler
def _raise_for_status(response: aiohttp.ClientResponse) -> aiohttp.ClientResponse:
    status: int = getattr(response, "status_code", 0) or getattr(response, "status", 0)
    if 200 <= status < 300:
        return response
    raw_text: object = getattr(response, "text", "")
    body = raw_text() if callable(raw_text) else raw_text
    message, detail = _error_detail(status, body if isinstance(body, str) else "")
    raise ApiError(message, status=status or None, detail=detail)


@error_handler
def _map_client_error(exc_type: type[BaseException], exc_val: BaseException, exc_tb: TracebackType | None) -> None:
    if isinstance(exc_val, TimeoutError):
        logger.warning("API timeout: %s", exc_val)
        msg = "Таймаут соединения с API. Попробуйте ещё раз."
        raise ApiError(msg) from exc_val
    if isinstance(exc_val, aiohttp.ClientConnectorError):
        logger.warning("API connection failed: %s", exc_val)
        msg = "Нет соединения с сервером. Проверьте интернет или доступность API."
        raise ApiError(msg) from exc_val
    if isinstance(exc_val, aiohttp.ClientError):
        logger.warning("API client error: %s", exc_val)
        msg = "Ошибка соединения с API. Попробуйте ещё раз."
        raise ApiError(msg) from exc_val


@_map_client_error
@_raise_for_status
@headers({"Accept": "application/json"})
class AscendApiRouter(Consumer):
    """Асинхронный Uplink Consumer для ASCEND API."""

    def __init__(self, base_url: str, client: AiohttpClient) -> None:
        super().__init__(base_url=base_url, client=client)

    @returns.json()
    @get("/days/today")
    async def day_today(self) -> DayView:
        """Сводка текущего дня."""
        raise NotImplementedError

    @returns.json()
    @get("/days/{day_date}", args={"day_date": Path})
    async def day_details(self, day_date: str) -> DayView:
        """Сводка дня по дате YYYY-MM-DD."""
        raise NotImplementedError

    @returns.json()
    @json()
    @post("/days/{day_date}/close", args={"day_date": Path, "payload": Body(dict)})
    async def close_day(self, day_date: str, payload: Mapping[str, JsonValue]) -> DayInfo:
        """Закрытие дня с необязательной причиной."""
        raise NotImplementedError

    @returns.json()
    @get("/body-metrics", args={"from_": Query("from"), "to": Query})
    async def list_metrics(
        self,
        from_: str | None = None,
        to: str | None = None,
    ) -> list[BodyMetric]:
        """Метрики тела за период."""
        raise NotImplementedError

    @returns.json()
    @json()
    @post("/body-metrics", args={"payload": Body(dict)})
    async def save_metric(self, payload: Mapping[str, JsonValue]) -> BodyMetric:
        """Создание или обновление метрик за дату."""
        raise NotImplementedError

    @returns.json()
    @get("/workouts/week", args={"date_": Query("date")})
    async def week_workouts(self, date_: str) -> list[Workout]:
        """Тренировки недели, содержащей дату."""
        raise NotImplementedError

    @returns.json()
    @json()
    @post("/workouts", args={"payload": Body(dict)})
    async def create_workout(self, payload: Mapping[str, JsonValue]) -> Workout:
        """Создание тренировки."""
        raise NotImplementedError

    @returns.json()
    @get("/exercises")
    async def list_exercises(self) -> list[Exercise]:
        """Справочник упражнений."""
        raise NotImplementedError

    @returns.json()
    @get("/workouts/{workout_id}/sets", args={"workout_id": Path})
    async def list_sets(self, workout_id: str) -> list[WorkoutSet]:
        """Подходы тренировки."""
        raise NotImplementedError

    @returns.json()
    @json()
    @post("/workouts/{workout_id}/sets", args={"workout_id": Path, "payload": Body(dict)})
    async def create_set(self, workout_id: str, payload: Mapping[str, JsonValue]) -> WorkoutSet:
        """Добавление подхода к тренировке."""
        raise NotImplementedError

    @returns.json()
    @get("/exercises/{exercise_id}/history", args={"exercise_id": Path})
    async def exercise_history(self, exercise_id: str) -> list[WorkoutSet]:
        """История подходов по упражнению."""
        raise NotImplementedError

    @returns.json()
    @get("/nutrition/daily-diary", args={"date_": Query("date")})
    async def daily_diary(self, date_: str) -> DailyDiary:
        """Агрегированный дневник питания за день."""
        raise NotImplementedError

    @returns.json()
    @get("/foods/search", args={"q": Query})
    async def search_foods(self, q: str = "") -> list[Food]:
        """Поиск продуктов по названию."""
        raise NotImplementedError

    @returns.json()
    @json()
    @post("/foods", args={"payload": Body(dict)})
    async def create_food(self, payload: Mapping[str, JsonValue]) -> Food:
        """Создание продукта."""
        raise NotImplementedError

    @returns.json()
    @get("/meals", args={"date_": Query("date")})
    async def list_meals(self, date_: str) -> list[MealSummary]:
        """Приёмы пищи за дату."""
        raise NotImplementedError

    @returns.json()
    @json()
    @post("/meals", args={"payload": Body(dict)})
    async def create_meal(self, payload: Mapping[str, JsonValue]) -> Meal:
        """Создание приёма пищи."""
        raise NotImplementedError

    @returns.json()
    @get("/meals/{meal_id}/entries", args={"meal_id": Path})
    async def list_entries(self, meal_id: str) -> list[FoodEntry]:
        """Записи продуктов в приёме пищи."""
        raise NotImplementedError

    @returns.json()
    @json()
    @post("/meals/{meal_id}/entries", args={"meal_id": Path, "payload": Body(dict)})
    async def add_entry(self, meal_id: str, payload: Mapping[str, JsonValue]) -> FoodEntry:
        """Добавление продукта в приём пищи."""
        raise NotImplementedError

    @returns.json()
    @delete("/entries/{entry_id}", args={"entry_id": Path})
    async def delete_entry(self, entry_id: str) -> dict[str, bool]:
        """Удаление записи питания."""
        raise NotImplementedError

    @returns.json()
    @get("/protocol/items")
    async def list_protocol_items(self) -> list[ProtocolItem]:
        """Активные элементы протокола."""
        raise NotImplementedError

    @returns.json()
    @json()
    @post("/protocol/items", args={"payload": Body(dict)})
    async def create_protocol_item(self, payload: Mapping[str, JsonValue]) -> ProtocolItem:
        """Создание элемента протокола."""
        raise NotImplementedError

    @returns.json()
    @json()
    @put("/protocol/items/{item_id}", args={"item_id": Path, "payload": Body(dict)})
    async def update_protocol_item(self, item_id: str, payload: Mapping[str, JsonValue]) -> ProtocolItem:
        """Обновление элемента протокола."""
        raise NotImplementedError

    @returns.json()
    @get("/protocol/items/{item_id}/schedule", args={"item_id": Path, "date_": Query("date")})
    async def protocol_schedule(
        self,
        item_id: str,
        date_: str,
    ) -> ProtocolSchedule:
        """Расписание и отметки элемента на дату."""
        raise NotImplementedError

    @returns.json()
    @json()
    @post("/protocol/items/{item_id}/log", args={"item_id": Path, "payload": Body(dict)})
    async def log_dose(self, item_id: str, payload: Mapping[str, JsonValue]) -> DoseLog:
        """Отметка приёма препарата."""
        raise NotImplementedError

    @returns.json()
    @get("/protocol/items/{item_id}/history", args={"item_id": Path})
    async def protocol_item_history(self, item_id: str) -> list[DoseLog]:
        """История приёмов элемента протокола."""
        raise NotImplementedError

    @returns.json()
    @get("/protocol/rotation")
    async def injection_rotation(self) -> InjectionRotation:
        """Карта ротации инъекций."""
        raise NotImplementedError

    @returns.json()
    @get("/protocol/sites/{site}/history", args={"site": Path})
    async def site_history(self, site: str) -> list[DoseLog]:
        """История инъекций в зону."""
        raise NotImplementedError

    @returns.json()
    @get("/analytics/calendar", args={"month": Query})
    async def calendar(self, month: str) -> list[CalendarDay]:
        """Календарь дней за месяц YYYY-MM."""
        raise NotImplementedError

    @returns.json()
    @get("/analytics/weight", args={"from_": Query("from"), "to": Query})
    async def weight_analytics(
        self,
        from_: str,
        to: str,
    ) -> WeightAnalytics:
        """Динамика веса и скользящие средние."""
        raise NotImplementedError

    @returns.json()
    @get("/analytics/nutrition", args={"from_": Query("from"), "to": Query})
    async def nutrition_analytics(
        self,
        from_: str,
        to: str,
    ) -> NutritionAnalytics:
        """Аналитика питания за период."""
        raise NotImplementedError

    @returns.json()
    @get("/analytics/protocol", args={"from_": Query("from"), "to": Query})
    async def protocol_analytics(
        self,
        from_: str,
        to: str,
    ) -> ProtocolAnalytics:
        """Выполнение протокола за период."""
        raise NotImplementedError

    @returns.json()
    @get("/lab/tests")
    async def list_lab_tests(self) -> list[LabTest]:
        """Список анализов с маркерами."""
        raise NotImplementedError

    @returns.json()
    @json()
    @post("/lab/tests", args={"payload": Body(dict)})
    async def create_lab_test(self, payload: Mapping[str, JsonValue]) -> LabTest:
        """Создание анализа."""
        raise NotImplementedError

    @returns.json()
    @json()
    @post("/lab/tests/{test_id}/markers", args={"test_id": Path, "payload": Body(dict)})
    async def add_lab_marker(self, test_id: str, payload: Mapping[str, JsonValue]) -> LabMarker:
        """Добавление маркера к анализу."""
        raise NotImplementedError

    @returns.json()
    @get("/lab/markers/history", args={"name": Query})
    async def marker_history(self, name: str) -> list[MarkerHistoryEntry]:
        """История значений маркера."""
        raise NotImplementedError
