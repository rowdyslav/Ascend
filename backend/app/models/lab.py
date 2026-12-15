from datetime import date
from typing import ClassVar

from beanie import Document, PydanticObjectId
from pymongo import ASCENDING, IndexModel


class LabTest(Document):
    user_id: PydanticObjectId
    date: date
    panel_name: str | None = None
    lab: str | None = None

    class Settings:
        name = "lab_tests"
        indexes: ClassVar[list[IndexModel | str]] = [IndexModel([("user_id", ASCENDING), ("date", ASCENDING)])]


class LabMarker(Document):
    test_id: PydanticObjectId
    category: str
    name: str
    value: float
    unit: str
    ref_min: float | None = None
    ref_max: float | None = None
    flag: str | None = None

    class Settings:
        name = "lab_markers"
        indexes: ClassVar[list[IndexModel | str]] = [IndexModel([("test_id", ASCENDING), ("name", ASCENDING)])]
