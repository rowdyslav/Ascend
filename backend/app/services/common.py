from collections.abc import Mapping, Sequence
from datetime import date, datetime, time

from beanie import Document, PydanticObjectId
from bson.errors import InvalidId
from fastapi import HTTPException

from app.core.config import get_settings
from app.models import User

type JSONValue = (
    str | int | float | bool | date | datetime | time | Sequence[JSONValue] | Mapping[str, JSONValue] | None
)


async def default_user_id() -> PydanticObjectId:
    settings = get_settings()
    user_id = PydanticObjectId(settings.default_user_id)
    if not await User.get(user_id):
        raise HTTPException(status_code=503, detail="Default user is not initialized")
    return user_id


def object_id(value: str) -> PydanticObjectId:
    try:
        return PydanticObjectId(value)
    except InvalidId as exc:
        raise HTTPException(status_code=422, detail="Invalid document id") from exc


def document_id(document: Document) -> PydanticObjectId:
    """Return the persisted MongoDB id of a Beanie document."""
    if document.id is None:
        raise RuntimeError(f"{type(document).__name__} has no MongoDB id")
    return document.id


async def get_document[T: Document](model: type[T], value: str) -> T:
    document = await model.get(object_id(value))
    if document is None:
        raise HTTPException(status_code=404, detail=f"{model.__name__} not found")
    return document


def dto(document: Document) -> dict[str, JSONValue]:
    """Convert a Beanie model to JSON-safe FastAPI content with a plain `id` key."""
    data: dict[str, JSONValue] = document.model_dump(mode="json", by_alias=True)
    if "_id" in data:
        data["id"] = data.pop("_id")
    return data
