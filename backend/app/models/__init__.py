from beanie import Document

from app.models.body_metric import BodyMetric
from app.models.day import Day
from app.models.lab import LabMarker, LabTest
from app.models.nutrition import Food, FoodEntry, Meal, Nutrients
from app.models.protocol import DoseLog, ProtocolItem
from app.models.user import User
from app.models.workout import Exercise, Workout, WorkoutSet

__all__ = [
    "ALL_MODELS",
    "BodyMetric",
    "Day",
    "DoseLog",
    "Exercise",
    "Food",
    "FoodEntry",
    "LabMarker",
    "LabTest",
    "Meal",
    "Nutrients",
    "ProtocolItem",
    "User",
    "Workout",
    "WorkoutSet",
]

ALL_MODELS: list[type[Document]] = [
    User,
    Day,
    BodyMetric,
    Exercise,
    Workout,
    WorkoutSet,
    Food,
    Meal,
    FoodEntry,
    ProtocolItem,
    DoseLog,
    LabTest,
    LabMarker,
]
