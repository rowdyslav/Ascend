from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.models import BodyMetric
from app.schemas import BodyMetricIn
from app.services.common import JSONValue, default_user_id, dto
from app.services.days import refresh_completion

router = APIRouter(prefix="/body-metrics", tags=["body metrics"])


@router.get("")
async def list_metrics(
    from_: Annotated[date | None, Query(alias="from")] = None,
    to: Annotated[date | None, Query()] = None,
) -> list[dict[str, JSONValue]]:
    user_id = await default_user_id()
    conditions: list[bool] = [BodyMetric.user_id == user_id]
    if from_ is not None:
        conditions.append(BodyMetric.date >= from_)
    if to is not None:
        conditions.append(BodyMetric.date <= to)
    return [dto(item) for item in await BodyMetric.find(*conditions).sort("+date").to_list()]


@router.post("")
async def create_metric(payload: BodyMetricIn) -> dict[str, JSONValue]:
    user_id = await default_user_id()
    current = await BodyMetric.find_one(BodyMetric.user_id == user_id, BodyMetric.date == payload.date)
    if current:
        for key, value in payload.model_dump().items():
            setattr(current, key, value)
        await current.save()
        item = current
    else:
        item = BodyMetric(user_id=user_id, **payload.model_dump())
        await item.insert()
    await refresh_completion(user_id, payload.date)
    return dto(item)
