import asyncio
from datetime import time

from beanie import PydanticObjectId, init_beanie  # pyright: ignore[reportUnknownVariableType]
from beanie.odm.utils.encoder import DEFAULT_CUSTOM_ENCODERS
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo.errors import PyMongoError

from app.core.config import get_settings
from app.models import ALL_MODELS, User
from app.services.common import JSONValue
from app.services.seed import seed_database

DB_CONNECT_ATTEMPTS = 20


def _encode_time(value: time) -> str:
    return value.strftime("%H:%M:%S")


def configure_encoders() -> None:
    """Teach Beanie to serialize `datetime.time` fields.

    Beanie 1.x knows `date` and `timedelta` but not `time`, so we store times as
    "HH:MM:SS" strings; Pydantic coerces them back into `time` on read.

    WARNING: this mutates a beanie-internal dict (DEFAULT_CUSTOM_ENCODERS).
    On every beanie upgrade, verify that time fields still round-trip correctly.
    """
    DEFAULT_CUSTOM_ENCODERS[time] = _encode_time


async def init_db() -> AsyncIOMotorClient[dict[str, JSONValue]]:
    settings = get_settings()
    configure_encoders()
    client: AsyncIOMotorClient[dict[str, JSONValue]] = AsyncIOMotorClient(
        settings.mongodb_uri, serverSelectionTimeoutMS=3000, tz_aware=True
    )
    for attempt in range(1, DB_CONNECT_ATTEMPTS + 1):
        try:
            await client.admin.command("ping")
            break
        except PyMongoError:
            if attempt == DB_CONNECT_ATTEMPTS:
                raise
            await asyncio.sleep(1)
    await init_beanie(database=client[settings.mongodb_db], document_models=ALL_MODELS)
    user_id = PydanticObjectId(settings.default_user_id)
    if not await User.get(user_id):
        await User(id=user_id, name="ASCEND User").insert()
    await seed_database(user_id)
    return client


def close_db(client: AsyncIOMotorClient[dict[str, JSONValue]]) -> None:
    client.close()
