from collections.abc import Callable
from datetime import date

import flet as ft

from app.api_client import ApiClient, ApiError
from app.api_types import Exercise, Workout, WorkoutSet
from app.components.buttons import IconButton as AppIconButton, PrimaryButton
from app.components.card import AppCard, section_title
from app.components.inputs import AppTextField
from app.components.loading import hide_loading, show_loading
from app.theme import COLORS, ERROR, TEXT_SECONDARY
from app.utils.feedback import show_snack


def workouts_screen(page: ft.Page, api: ApiClient, navigate: Callable[[int], None]) -> ft.Control:
    root = ft.Column(expand=True)

    def draw() -> None:
        overlay = show_loading(page, "Загрузка данных...")

        async def _fetch_and_build() -> list[ft.Control]:
            try:
                today = date.today().isoformat()
                week = await api.list_week_workouts(today)
                workout = next((item for item in week if item.date == today), None)
                exercises = await api.list_exercises()
            except ApiError as exc:
                return [ft.Text(str(exc), color=ERROR)]

            if workout is None:

                async def create_workout(_: ft.Event[ft.Button]) -> None:
                    try:
                        await api.create_workout(today)
                        draw()
                    except ApiError as exc:
                        show_snack(page, str(exc), True)

                empty_controls: list[ft.Control] = [
                    ft.Text("Нет тренировки на сегодня", color=TEXT_SECONDARY),
                    PrimaryButton(
                        "Создать тренировку", on_click=lambda e: page.run_task(create_workout, e), expand=True
                    ),
                ]
                return [
                    ft.ListView(
                        expand=True,
                        padding=16,
                        spacing=12,
                        controls=[
                            AppCard(ft.Column(empty_controls, spacing=10, tight=True)),
                        ],
                    )
                ]

            return [
                ft.ListView(expand=True, padding=16, spacing=12, controls=[await active_session(workout, exercises)])
            ]

        async def _load() -> None:
            try:
                controls = await _fetch_and_build()
                root.controls.clear()
                root.controls.extend(controls)
            finally:
                hide_loading(page, overlay)
                page.update()

        page.run_task(_load)

    async def last_session_text(exercise_id: str, workout_id: str) -> str | None:
        try:
            history = await api.get_exercise_history(exercise_id)
        except ApiError:
            return None
        previous = [item for item in history if item.workout_id != workout_id and item.workout_date]
        if not previous:
            return None
        last_date = max(day for item in previous if (day := item.workout_date))
        session_sets = sorted(
            (item for item in previous if item.workout_date == last_date),
            key=lambda item: (item.order, item.set_number),
        )
        text = " · ".join(f"{item.weight_kg:.0f}кг × {item.reps}" for item in session_sets[-4:])
        return f"Прошлый ({last_date}): {text}"

    async def active_session(workout: Workout, exercises: list[Exercise]) -> ft.Control:
        try:
            current_sets = await api.list_workout_sets(workout.id)
        except ApiError:
            current_sets = []
        grouped: dict[str, list[WorkoutSet]] = {}
        for item in current_sets:
            grouped.setdefault(item.exercise_id, []).append(item)
        selected_exercise = ft.Dropdown(
            label="Упражнение",
            options=[ft.dropdown.Option(key=item.id, text=item.name) for item in exercises],
            expand=True,
        )
        weight = AppTextField("Вес, кг", keyboard_type=ft.KeyboardType.NUMBER)
        weight.width = 105
        reps = AppTextField("Повторы", keyboard_type=ft.KeyboardType.NUMBER)
        reps.width = 95
        rir = AppTextField("RIR", keyboard_type=ft.KeyboardType.NUMBER, value="2")
        rir.width = 70
        rest = AppTextField("Отдых, сек", keyboard_type=ft.KeyboardType.NUMBER, value="90")
        rest.width = 110
        last_hint = ft.Text("", size=12, color=TEXT_SECONDARY)
        expanded: dict[str, bool] = {}

        def exercise_name(exercise_id: str) -> str:
            return next((item.name for item in exercises if item.id == exercise_id), "Упражнение")

        async def on_select(_: ft.Event[ft.Dropdown]) -> None:
            if selected_exercise.value:
                last_hint.value = await last_session_text(selected_exercise.value, workout.id) or ""
                last_hint.update()

        selected_exercise.on_select = lambda e: page.run_task(on_select, e)

        async def add_set(_: ft.Event[ft.Button]) -> None:
            try:
                if not selected_exercise.value:
                    msg = "Выберите упражнение"
                    raise ValueError(msg)
                existing = grouped.get(selected_exercise.value, [])
                payload = {
                    "exercise_id": selected_exercise.value,
                    "order": len(grouped),
                    "set_number": len(existing) + 1,
                    "weight_kg": float(weight.value or ""),
                    "reps": int(reps.value or ""),
                    "rir": int(rir.value) if rir.value else None,
                    "rest_sec": int(rest.value) if rest.value else None,
                }
                await api.create_workout_set(workout.id, payload)
                show_snack(page, "Сет сохранён")
                draw()
            except (TypeError, ValueError, ApiError) as exc:
                show_snack(page, str(exc), True)

        async def toggle_expand(exercise_id: str) -> None:
            expanded[exercise_id] = not expanded.get(exercise_id, True)
            draw()

        async def _build_exercise_block(exercise_id: str) -> ft.Container:
            items = grouped[exercise_id]
            name = exercise_name(exercise_id)
            previous = await last_session_text(exercise_id, workout.id) or "Прошлый: нет данных"
            is_open = expanded.get(exercise_id, True)
            header = ft.Container(
                content=ft.Row(
                    [
                        ft.Column(
                            [
                                ft.Text(name, weight=ft.FontWeight.W_600, size=15),
                                ft.Text(f"{len(items)} сетов", size=12, color=TEXT_SECONDARY),
                            ],
                            expand=True,
                            spacing=2,
                        ),
                        AppIconButton(
                            ft.Icons.KEYBOARD_ARROW_UP if is_open else ft.Icons.KEYBOARD_ARROW_DOWN,
                            on_click=lambda _, value=exercise_id: page.run_task(toggle_expand, value),
                            color=TEXT_SECONDARY,
                            bg="transparent",
                        ),
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                on_click=lambda _, value=exercise_id: page.run_task(toggle_expand, value),
                ink=True,
                border_radius=8,
                padding=ft.Padding.symmetric(horizontal=4, vertical=2),
            )
            group_controls: list[ft.Control] = [header]
            if is_open:
                group_controls.append(ft.Text(previous, size=12, color=TEXT_SECONDARY))
                group_controls.extend(
                    AppCard(
                        ft.Row(
                            [
                                ft.Text(f"Сет {item.set_number}", width=52, color=TEXT_SECONDARY, size=12),
                                ft.Text(f"{item.weight_kg:.0f} кг × {item.reps}", expand=True),
                            ]
                        ),
                        padding=12,
                    )
                    for item in items
                )
            return ft.Container(
                content=ft.Column(group_controls, spacing=8, tight=True),
                padding=12,
                border_radius=12,
                bgcolor=COLORS["bg_tertiary"],
            )

        exercise_blocks = [await _build_exercise_block(exercise_id) for exercise_id in grouped]

        session_controls: list[ft.Control] = [
            section_title(workout.name),
            *(
                exercise_blocks
                or [ft.Container(content=ft.Text("Добавьте первое упражнение", color=TEXT_SECONDARY), padding=6)]
            ),
            ft.Divider(),
            ft.Text("Добавить сет", size=16, weight=ft.FontWeight.W_600),
            ft.Row([selected_exercise]),
            ft.Row([weight, reps], wrap=True),
            last_hint,
            ft.Row([rir, rest], wrap=True),
            PrimaryButton("Сет", icon=ft.Icons.ADD, on_click=lambda e: page.run_task(add_set, e), expand=True),
        ]
        return AppCard(ft.Column(session_controls, spacing=10, tight=True))

    draw()
    return root
