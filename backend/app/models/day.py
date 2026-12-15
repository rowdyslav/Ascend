from datetime import UTC, date, datetime
from typing import ClassVar

from beanie import Document, PydanticObjectId
from pydantic import Field
from pymongo import ASCENDING, IndexModel


class Day(Document):
    user_id: PydanticObjectId
    date: date
    day_type: str = "training"
    completion_pct: float = 0.0
    closed: bool = False
    close_reason: str | None = None
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "days"
        indexes: ClassVar[list[IndexModel | str]] = [
            IndexModel([("user_id", ASCENDING), ("date", ASCENDING)], unique=True)
        ]
