"""Типизированные Pydantic-модели для контрактов API ASCEND."""

from pydantic import BaseModel, ConfigDict, Field

type JsonScalar = str | int | float | bool | None
type JsonValue = JsonScalar | list[JsonValue] | dict[str, JsonValue]
type JsonObject = dict[str, JsonValue]


class ApiError(RuntimeError):
    """Ошибка обращения к API с сообщением, понятным пользователю."""

    def __init__(self, message: str, status: int | None = None, detail: JsonValue = None) -> None:
        super().__init__(message)
        self.status = status
        self.detail = detail


class APIModel(BaseModel):
    """Базовая Pydantic v2-модель для ответов API."""

    model_config = ConfigDict(populate_by_name=True, str_strip_whitespace=True)


class Nutrients(APIModel):
    kcal: float = 0.0
    protein_g: float = 0.0
    fat_g: float = 0.0
    carbs_g: float = 0.0
    water_ml: float = 0.0
    fiber_g: float | None = None
    sugar_g: float | None = None
    saturated_fat_g: float | None = None
    sodium_mg: float | None = None
    potassium_mg: float | None = None
    calcium_mg: float | None = None
    magnesium_mg: float | None = None
    iron_mg: float | None = None
    zinc_mg: float | None = None
    vit_a_mcg: float | None = None
    vit_c_mg: float | None = None
    vit_d_mcg: float | None = None
    vit_e_mg: float | None = None
    vit_k_mcg: float | None = None
    vit_b1_mg: float | None = None
    vit_b2_mg: float | None = None
    vit_b3_mg: float | None = None
    vit_b5_mg: float | None = None
    vit_b6_mg: float | None = None
    vit_b9_mcg: float | None = None
    vit_b12_mcg: float | None = None
    omega3_g: float | None = None

    def get(self, key: str, default: float | None = None) -> float | None:
        value: object = getattr(self, key, default)
        return float(value) if isinstance(value, (int, float)) else default


class MacroAverages(APIModel):
    kcal: float = 0.0
    protein_g: float = 0.0
    fat_g: float = 0.0
    carbs_g: float = 0.0


class Food(APIModel):
    id: str
    name: str
    per_100g: Nutrients


class RecentFood(APIModel):
    id: str
    name: str
    kcal: float


class FoodEntry(APIModel):
    id: str
    food_id: str
    weight_g: float
    nutrients: Nutrients
    food: Food | None = None


class Meal(APIModel):
    id: str
    date: str
    meal_type: str


class MealSummary(Meal):
    entry_count: int = 0
    nutrients: Nutrients


class MealWithEntries(Meal):
    entries: list[FoodEntry] = Field(default_factory=list[FoodEntry])


class DailyDiary(APIModel):
    date: str
    totals: Nutrients
    goals: dict[str, float]
    remaining: dict[str, float]
    percent: dict[str, float]
    meals: list[MealWithEntries]


class RecipeEntry(APIModel):
    food_id: str
    weight_g: float
    name: str


class Recipe(APIModel):
    meal_type: str
    entries: list[RecipeEntry]


class BodyMetric(APIModel):
    id: str
    date: str
    weight_kg: float
    sleep_hours: float | None = None
    sleep_quality: int | None = None
    wellbeing: int | None = None
    energy: int | None = None
    appetite: int | None = None
    mood: int | None = None

    def get(self, key: str) -> float | int | str | None:
        value: object = getattr(self, key, None)
        if value is None or isinstance(value, (str, int, float)):
            return value
        return None


class DayInfo(APIModel):
    date: str
    day_type: str = "training"
    completion_pct: float = 0.0
    closed: bool = False
    close_reason: str | None = None


class Workout(APIModel):
    id: str
    date: str
    name: str
    completed: bool = False
    is_rest_day: bool = False
    total_tonnage: float = 0.0
    duration_min: int | None = None
    comment: str | None = None


class ProtocolItem(APIModel):
    id: str
    name: str
    category: str
    planned_dose_value: float
    planned_dose_unit: str
    schedule_times: list[str] = Field(default_factory=list[str])
    weekdays: list[int] = Field(default_factory=list[int])
    route: str | None = None
    default_site: str | None = None
    start_date: str
    end_date: str | None = None
    stock_remaining: float | None = None
    is_required: bool = True
    archived: bool = False


class DayProtocolItem(ProtocolItem):
    taken: bool = False


class DoseLog(APIModel):
    id: str
    item_id: str
    date: str
    time: str
    status: str = "taken"
    actual_dose_value: float
    actual_dose_unit: str
    site: str | None = None
    side: str | None = None
    reaction: str | None = None
    comment: str | None = None
    confirmed: bool = True


class Uncompleted(APIModel):
    protocol: list[str] = Field(default_factory=list[str])
    workout: bool = False
    nutrition: bool = False
    metrics: bool = False


class DayView(APIModel):
    day: DayInfo
    metric: BodyMetric | None = None
    workouts: list[Workout] = Field(default_factory=list[Workout])
    meal_count: int = 0
    nutrition: dict[str, float | None]
    protocol: list[DayProtocolItem] = Field(default_factory=list[DayProtocolItem])
    uncompleted: Uncompleted


class ProtocolSchedule(APIModel):
    item: ProtocolItem
    date: str
    due: bool
    scheduled_times: list[str] = Field(default_factory=list[str])
    logs: list[DoseLog] = Field(default_factory=list[DoseLog])


class InjectionRotation(APIModel):
    zones: dict[str, str | None]
    suggestion: str


class Exercise(APIModel):
    id: str
    name: str


class WorkoutSet(APIModel):
    id: str
    workout_id: str
    exercise_id: str
    order: int
    set_number: int
    weight_kg: float
    reps: int
    rir: int | None = None
    rest_sec: int | None = None
    is_warmup: bool = False
    is_pr: bool = False
    one_rm: float = 0.0
    workout_date: str | None = None


class CalendarDay(APIModel):
    date: str
    completion_pct: float = 0.0
    closed: bool = False
    color: str
    has_lab: bool = False


class WeightPoint(APIModel):
    date: str
    weight_kg: float


class MovingAverage(APIModel):
    date: str
    value: float


class WeightAnalytics(APIModel):
    points: list[WeightPoint] = Field(default_factory=list[WeightPoint])
    ma7: list[MovingAverage] = Field(default_factory=list[MovingAverage])
    ma30: list[MovingAverage] = Field(default_factory=list[MovingAverage])
    delta: float = 0.0


class NutritionDaily(MacroAverages):
    date: str


class NutritionAnalytics(APIModel):
    daily: list[NutritionDaily] = Field(default_factory=list[NutritionDaily])
    averages: MacroAverages
    over_calorie_days: list[str] = Field(default_factory=list[str])


class MissedItem(APIModel):
    item: str
    missed: int


class StockWarning(APIModel):
    name: str
    stock_remaining: float


class ProtocolAnalytics(APIModel):
    completion_pct: float = 0.0
    top_missed: list[MissedItem] = Field(default_factory=list[MissedItem])
    stock_warnings: list[StockWarning] = Field(default_factory=list[StockWarning])


class LabMarker(APIModel):
    id: str
    test_id: str = ""
    category: str = ""
    name: str
    value: float
    unit: str
    ref_min: float | None = None
    ref_max: float | None = None
    flag: str | None = None


class LabTest(APIModel):
    id: str
    date: str
    panel_name: str | None = None
    lab: str | None = None
    marker_count: int = 0
    markers: list[LabMarker] = Field(default_factory=list[LabMarker])


class MarkerHistoryEntry(APIModel):
    id: str
    name: str
    value: float
    unit: str
    test_date: str
    panel_name: str | None = None
