from datetime import date, timedelta
from typing import Annotated

from beanie.odm.operators.find.comparison import In
from fastapi import APIRouter, HTTPException, Query

from app.models import Exercise, Workout, WorkoutSet
from app.schemas import ExerciseIn, WorkoutIn, WorkoutSetIn, WorkoutUpdate
from app.services.common import JSONValue, default_user_id, document_id, dto, get_document, object_id
from app.services.days import refresh_completion
from app.services.workouts import epley_1rm, exercise_previous_max, recalculate_tonnage

router = APIRouter(tags=["workouts"])


@router.get("/workouts/week")
async def week_plan(date_: Annotated[date, Query(alias="date")]) -> list[dict[str, JSONValue]]:
    user_id = await default_user_id()
    monday = date_ - timedelta(days=date_.weekday())
    sunday = monday + timedelta(days=6)
    items = (
        await Workout.find(Workout.user_id == user_id, Workout.date >= monday, Workout.date <= sunday)
        .sort("+date")
        .to_list()
    )
    return [dto(item) for item in items]


@router.post("/workouts")
async def create_workout(payload: WorkoutIn) -> dict[str, JSONValue]:
    user_id = await default_user_id()
    workout = Workout(user_id=user_id, **payload.model_dump())
    await workout.insert()
    await refresh_completion(user_id, workout.date)
    return dto(workout)


@router.put("/workouts/{workout_id}")
async def update_workout(workout_id: str, payload: WorkoutUpdate) -> dict[str, JSONValue]:
    workout = await get_document(Workout, workout_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(workout, key, value)
    await workout.save()
    await refresh_completion(workout.user_id, workout.date)
    return dto(workout)


@router.get("/workouts/{workout_id}")
async def get_workout(workout_id: str) -> dict[str, JSONValue]:
    return dto(await get_document(Workout, workout_id))


@router.post("/workouts/{workout_id}/sets")
async def create_set(workout_id: str, payload: WorkoutSetIn) -> dict[str, JSONValue]:
    workout = await get_document(Workout, workout_id)
    exercise_id = object_id(payload.exercise_id)
    if not await Exercise.get(exercise_id):
        raise HTTPException(status_code=404, detail="Exercise not found")
    workout_id_value = document_id(workout)
    previous = await exercise_previous_max(exercise_id, workout_id_value)
    workout_set = WorkoutSet(
        workout_id=workout_id_value,
        exercise_id=exercise_id,
        **payload.model_dump(exclude={"exercise_id"}),
    )
    await workout_set.insert()
    await recalculate_tonnage(workout)
    one_rm = epley_1rm(workout_set.weight_kg, workout_set.reps)
    return {**dto(workout_set), "one_rm": one_rm, "is_pr": one_rm > previous}


@router.get("/workouts/{workout_id}/sets")
async def list_sets(workout_id: str) -> list[dict[str, JSONValue]]:
    workout = await get_document(Workout, workout_id)
    items = await WorkoutSet.find(WorkoutSet.workout_id == document_id(workout)).sort("+order", "+set_number").to_list()
    return [{**dto(item), "one_rm": epley_1rm(item.weight_kg, item.reps)} for item in items]


@router.get("/exercises")
async def list_exercises() -> list[dict[str, JSONValue]]:
    user_id = await default_user_id()
    items = await Exercise.find(Exercise.user_id == user_id).sort("+name").to_list()
    return [dto(item) for item in items]


@router.post("/exercises")
async def create_exercise(payload: ExerciseIn) -> dict[str, JSONValue]:
    item = Exercise(user_id=await default_user_id(), **payload.model_dump())
    await item.insert()
    return dto(item)


@router.get("/exercises/{exercise_id}/history")
async def exercise_history(exercise_id: str) -> list[dict[str, JSONValue]]:
    exercise = await get_document(Exercise, exercise_id)
    sets = await WorkoutSet.find(WorkoutSet.exercise_id == document_id(exercise)).sort("-id").to_list()
    workout_ids = list({item.workout_id for item in sets})
    workouts = {document_id(item): item for item in await Workout.find(In(Workout.id, workout_ids)).to_list()}
    return [
        {
            **dto(item),
            "workout_date": workouts[item.workout_id].date if item.workout_id in workouts else None,
            "one_rm": epley_1rm(item.weight_kg, item.reps),
        }
        for item in sets
    ]
