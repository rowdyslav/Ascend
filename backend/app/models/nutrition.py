from datetime import date
from typing import ClassVar

from beanie import Document, PydanticObjectId
from pydantic import BaseModel
from pymongo import ASCENDING, IndexModel


class Nutrients(BaseModel):
    """Embedded subdocument: Beanie 1.x embeds plain Pydantic models."""

    kcal: float = 0
    protein_g: float = 0
    fat_g: float = 0
    carbs_g: float = 0
    fiber_g: float | None = None
    sugar_g: float | None = None
    saturated_fat_g: float | None = None
    sodium_mg: float | None = None
    potassium_mg: float | None = None
    calcium_mg: float | None = None
    magnesium_mg: float | None = None
    iron_mg: float | None = None
    zinc_mg: float | None = None
    vit_a_mcg: float | None = None
    vit_c_mg: float | None = None
    vit_d_mcg: float | None = None
    vit_e_mg: float | None = None
    vit_k_mcg: float | None = None
    vit_b1_mg: float | None = None
    vit_b2_mg: float | None = None
    vit_b3_mg: float | None = None
    vit_b5_mg: float | None = None
    vit_b6_mg: float | None = None
    vit_b9_mcg: float | None = None
    vit_b12_mcg: float | None = None
    omega3_g: float | None = None
    water_ml: float = 0


class Food(Document):
    name: str
    brand: str | None = None
    barcode: str | None = None
    per_100g: Nutrients
    source: str = "manual"

    class Settings:
        name = "foods"
        indexes: ClassVar[list[IndexModel | str]] = ["name", "barcode"]


class Meal(Document):
    user_id: PydanticObjectId
    date: date
    meal_type: str

    class Settings:
        name = "meals"
        indexes: ClassVar[list[IndexModel | str]] = [
            IndexModel([("user_id", ASCENDING), ("date", ASCENDING), ("meal_type", ASCENDING)], unique=True)
        ]


class FoodEntry(Document):
    meal_id: PydanticObjectId
    food_id: PydanticObjectId
    weight_g: float
    nutrients: Nutrients

    class Settings:
        name = "food_entries"
        indexes: ClassVar[list[IndexModel | str]] = ["meal_id"]
