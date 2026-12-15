from datetime import date, time
from typing import ClassVar

from beanie import Document, PydanticObjectId
from pydantic import Field
from pymongo import ASCENDING, IndexModel


class ProtocolItem(Document):
    user_id: PydanticObjectId
    name: str
    category: str
    planned_dose_value: float
    planned_dose_unit: str
    schedule_times: list[time] = Field(default_factory=list[time])
    weekdays: list[int] = Field(default_factory=list[int])
    route: str | None = None
    default_site: str | None = None
    start_date: date
    end_date: date | None = None
    stock_remaining: float | None = None
    is_required: bool = True
    archived: bool = False

    class Settings:
        name = "protocol_items"
        indexes: ClassVar[list[IndexModel | str]] = ["user_id"]


class DoseLog(Document):
    user_id: PydanticObjectId
    item_id: PydanticObjectId
    date: date
    time: time
    actual_dose_value: float
    actual_dose_unit: str
    status: str = "taken"
    site: str | None = None
    side: str | None = None
    reaction: str | None = None
    comment: str | None = None
    confirmed: bool = True

    class Settings:
        name = "dose_logs"
        indexes: ClassVar[list[IndexModel | str]] = [
            IndexModel([("item_id", ASCENDING), ("date", ASCENDING), ("time", ASCENDING)])
        ]
