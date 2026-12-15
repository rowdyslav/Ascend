"""Request/response DTOs used by the ASCEND API."""

from datetime import date, time

from pydantic import BaseModel, ConfigDict, Field

from app.models.nutrition import Nutrients

type TimeOfDay = time


class DTO(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DayCloseIn(DTO):
    reason: str | None = None


class BodyMetricIn(DTO):
    date: date
    weight_kg: float
    sleep_hours: float | None = Field(default=None, ge=0, le=24)
    sleep_quality: int | None = Field(default=None, ge=1, le=10)
    wellbeing: int | None = Field(default=None, ge=1, le=10)
    energy: int | None = Field(default=None, ge=1, le=10)
    appetite: int | None = Field(default=None, ge=1, le=10)
    mood: int | None = Field(default=None, ge=1, le=10)


class ExerciseIn(DTO):
    name: str
    muscle_group: str
    equipment: str | None = None


class WorkoutIn(DTO):
    date: date
    name: str
    is_rest_day: bool = False
    completed: bool = False
    duration_min: int | None = None
    difficulty: int | None = Field(default=None, ge=1, le=10)
    pump: int | None = Field(default=None, ge=1, le=10)
    energy_level: int | None = Field(default=None, ge=1, le=10)
    pain: bool | None = None
    comment: str | None = None


class WorkoutUpdate(DTO):
    name: str | None = None
    is_rest_day: bool | None = None
    completed: bool | None = None
    duration_min: int | None = None
    difficulty: int | None = Field(default=None, ge=1, le=10)
    pump: int | None = Field(default=None, ge=1, le=10)
    energy_level: int | None = Field(default=None, ge=1, le=10)
    pain: bool | None = None
    comment: str | None = None


class WorkoutSetIn(DTO):
    exercise_id: str
    order: int = 0
    set_number: int = 1
    weight_kg: float = Field(ge=0)
    reps: int = Field(ge=1)
    rir: int | None = Field(default=None, ge=0, le=10)
    rpe: float | None = Field(default=None, ge=1, le=10)
    rest_sec: int | None = Field(default=None, ge=0)
    tempo: str | None = None
    is_warmup: bool = False
    is_failure: bool = False
    is_dropset: bool = False
    is_superset: bool = False
    comment: str | None = None


class FoodIn(DTO):
    name: str
    brand: str | None = None
    barcode: str | None = None
    per_100g: Nutrients
    source: str = "manual"


class MealIn(DTO):
    date: date
    meal_type: str


class FoodEntryIn(DTO):
    food_id: str
    weight_g: float = Field(gt=0)


class ProtocolItemIn(DTO):
    name: str
    category: str
    planned_dose_value: float = Field(ge=0)
    planned_dose_unit: str
    schedule_times: list[TimeOfDay] = Field(default_factory=list[TimeOfDay])
    weekdays: list[int] = Field(default_factory=list[int])
    route: str | None = None
    default_site: str | None = None
    start_date: date
    end_date: date | None = None
    stock_remaining: float | None = None
    is_required: bool = True
    archived: bool = False


class ProtocolItemUpdate(DTO):
    name: str | None = None
    category: str | None = None
    planned_dose_value: float | None = None
    planned_dose_unit: str | None = None
    schedule_times: list[TimeOfDay] | None = None
    weekdays: list[int] | None = None
    route: str | None = None
    default_site: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    stock_remaining: float | None = None
    is_required: bool | None = None
    archived: bool | None = None


class DoseLogIn(DTO):
    actual_dose_value: float | None = None
    actual_dose_unit: str | None = None
    time: TimeOfDay | None = None
    status: str = "taken"
    site: str | None = None
    side: str | None = None
    reaction: str | None = None
    comment: str | None = None
    confirmed: bool = True
    force_duplicate: bool = False


class LabTestIn(DTO):
    date: date
    panel_name: str | None = None
    lab: str | None = None


class LabMarkerIn(DTO):
    category: str
    name: str
    value: float
    unit: str
    ref_min: float | None = None
    ref_max: float | None = None


class LabCompareIn(DTO):
    marker: str
    test_ids: list[str]
