from datetime import date
from typing import ClassVar

from beanie import Document, PydanticObjectId
from pymongo import ASCENDING, IndexModel


class Exercise(Document):
    user_id: PydanticObjectId
    name: str
    muscle_group: str
    equipment: str | None = None

    class Settings:
        name = "exercises"


class Workout(Document):
    user_id: PydanticObjectId
    date: date
    name: str
    is_rest_day: bool = False
    completed: bool = False
    duration_min: int | None = None
    difficulty: int | None = None
    pump: int | None = None
    energy_level: int | None = None
    pain: bool | None = None
    comment: str | None = None
    total_tonnage: float = 0.0

    class Settings:
        name = "workouts"
        indexes: ClassVar[list[IndexModel | str]] = [IndexModel([("user_id", ASCENDING), ("date", ASCENDING)])]


class WorkoutSet(Document):
    workout_id: PydanticObjectId
    exercise_id: PydanticObjectId
    order: int
    set_number: int
    weight_kg: float
    reps: int
    rir: int | None = None
    rpe: float | None = None
    rest_sec: int | None = None
    tempo: str | None = None
    is_warmup: bool = False
    is_failure: bool = False
    is_dropset: bool = False
    is_superset: bool = False
    comment: str | None = None

    class Settings:
        name = "workout_sets"
        indexes: ClassVar[list[IndexModel | str]] = [
            IndexModel([("workout_id", ASCENDING), ("order", ASCENDING), ("set_number", ASCENDING)])
        ]
