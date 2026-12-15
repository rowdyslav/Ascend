from datetime import date
from typing import ClassVar

from beanie import Document, PydanticObjectId
from pymongo import ASCENDING, IndexModel


class BodyMetric(Document):
    user_id: PydanticObjectId
    date: date
    weight_kg: float
    sleep_hours: float | None = None
    sleep_quality: int | None = None
    wellbeing: int | None = None
    energy: int | None = None
    appetite: int | None = None
    mood: int | None = None

    class Settings:
        name = "body_metrics"
        indexes: ClassVar[list[IndexModel | str]] = [
            IndexModel([("user_id", ASCENDING), ("date", ASCENDING)], unique=True)
        ]
