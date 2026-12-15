from app.models.nutrition import Nutrients

ALWAYS_PRESENT_NUTRIENTS = frozenset({"kcal", "protein_g", "fat_g", "carbs_g", "water_ml"})


def scale_nutrients(per_100g: Nutrients, weight_g: float) -> Nutrients:
    """Scale every nutrient, including optional micronutrients, to a portion."""
    multiplier = weight_g / 100.0
    values: dict[str, float | None] = per_100g.model_dump()
    scaled = {key: (value * multiplier if value is not None else None) for key, value in values.items()}
    return Nutrients.model_validate(scaled)


def add_nutrients(items: list[Nutrients]) -> Nutrients:
    totals: dict[str, float | None] = {}
    for field in Nutrients.model_fields:
        values: list[float] = [getattr(item, field) for item in items if getattr(item, field) is not None]
        totals[field] = sum(values) if values else (0.0 if field in ALWAYS_PRESENT_NUTRIENTS else None)
    return Nutrients.model_validate(totals)
