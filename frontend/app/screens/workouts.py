import asyncio
from collections.abc import Callable
from datetime import date

import flet as ft

from app.api_client import ApiClient, ApiError
from app.api_types import Exercise, Workout, WorkoutSet
from app.components.buttons import IconButton as AppIconButton, PrimaryButton, submit_task
from app.components.card import AppCard, section_title
from app.components.chips import Chip
from app.components.inputs import AppTextField
from app.theme import ACCENT, COLORS, SUCCESS, TEXT_SECONDARY
from app.utils.async_loader import load_screen
from app.utils.feedback import show_snack


def workouts_screen(page: ft.Page, api: ApiClient, navigate: Callable[[int], None]) -> ft.Control:
    root = ft.Column(expand=True)

    async def build() -> list[ft.Control]:
        today = date.today().isoformat()
        week, exercises = await asyncio.gather(api.list_week_workouts(today), api.list_exercises())
        workout = next((item for item in week if item.date == today), None)

        if workout is None:

            async def create_workout() -> None:
                try:
                    await api.create_workout(today)
                    show_snack(page, "Тренировка создана")
                    load_screen(page, build, root, full_screen=False)
                except ApiError as exc:
                    show_snack(page, str(exc), error=True)

            create_button = PrimaryButton(
                "Создать тренировку", on_click=lambda _: submit_task(page, create_button, create_workout), expand=True
            )
            return [
                ft.ListView(
                    expand=True,
                    padding=16,
                    spacing=12,
                    controls=[
                        AppCard(
                            ft.Column(
                                [
                                    ft.Icon(ft.Icons.FITNESS_CENTER, size=36, color=ACCENT),
                                    ft.Text("Нет тренировки на сегодня", size=16, weight=ft.FontWeight.W_600),
                                    ft.Text("Создайте тренировку, чтобы записывать подходы и следить за тоннажем."),
                                    create_button,
                                ],
                                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                spacing=10,
                                tight=True,
                            )
                        )
                    ],
                )
            ]

        return [ft.ListView(expand=True, padding=16, spacing=12, controls=[await active_session(workout, exercises)])]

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
        text = " · ".join(f"{item.weight_kg:g}кг × {item.reps}" for item in session_sets[-4:])
        return f"Прошлый ({last_date[5:]}): {text}"

    async def active_session(workout: Workout, exercises: list[Exercise]) -> ft.Control:
        current_sets = await api.list_workout_sets(workout.id)
        grouped: dict[str, list[WorkoutSet]] = {}
        for item in current_sets:
            grouped.setdefault(item.exercise_id, []).append(item)
        history_cache: dict[str, str] = {}
        expanded: dict[str, bool] = {}

        selected_exercise = ft.Dropdown(
            label="Упражнение",
            options=[ft.dropdown.Option(key=item.id, text=item.name) for item in exercises],
            expand=True,
        )
        weight = AppTextField("Вес, кг", keyboard_type=ft.KeyboardType.NUMBER, value="")
        weight.width = 100
        weight.content_padding = ft.Padding.symmetric(horizontal=10, vertical=12)
        reps = AppTextField("Повторы", keyboard_type=ft.KeyboardType.NUMBER, value="")
        reps.width = 104
        reps.content_padding = ft.Padding.symmetric(horizontal=10, vertical=12)
        rir = AppTextField("RIR", keyboard_type=ft.KeyboardType.NUMBER, value="2")
        rir.width = 76
        rest = AppTextField("Отдых, сек", keyboard_type=ft.KeyboardType.NUMBER, value="90")
        rest.width = 108
        warmup = ft.Checkbox(label="Разминочный", value=False)
        last_hint = ft.Text("", size=12, color=TEXT_SECONDARY)
        blocks_column = ft.Column(spacing=10, tight=True)

        def exercise_name(exercise_id: str) -> str:
            return next((item.name for item in exercises if item.id == exercise_id), "Упражнение")

        def step_field(field: ft.TextField, step: float, is_int: bool = False) -> ft.Row:
            def bump(direction: float) -> None:
                try:
                    current = float((field.value or "0").replace(",", "."))
                except ValueError:
                    current = 0.0
                nxt = max(0.0, current + direction * step)
                field.value = str(round(nxt) if is_int else round(nxt, 2))
                field.update()

            return ft.Row(
                [
                    AppIconButton(ft.Icons.REMOVE, size=32, icon_size=16, on_click=lambda _: bump(-1)),
                    field,
                    AppIconButton(ft.Icons.ADD, size=32, icon_size=16, on_click=lambda _: bump(1)),
                ],
                spacing=4,
                tight=True,
            )

        async def on_select(_: ft.Event[ft.Dropdown]) -> None:
            if selected_exercise.value:
                exercise_id = selected_exercise.value
                if exercise_id not in history_cache:
                    history_cache[exercise_id] = await last_session_text(exercise_id, workout.id) or ""
                last_hint.value = history_cache[exercise_id] or "Прошлых подходов нет"
                last_hint.update()

        selected_exercise.on_select = lambda e: page.run_task(on_select, e)

        def fill_form(item: WorkoutSet) -> None:
            selected_exercise.value = item.exercise_id
            weight.value = f"{item.weight_kg:g}"
            reps.value = str(item.reps)
            rir.value = "" if item.rir is None else str(item.rir)
            rest.value = "" if item.rest_sec is None else str(item.rest_sec)
            warmup.value = item.is_warmup
            for control in (selected_exercise, weight, reps, rir, rest, warmup):
                control.update()
            show_snack(page, "Подход подставлен в форму")

        def toggle_expand(exercise_id: str) -> None:
            expanded[exercise_id] = not expanded.get(exercise_id, True)
            blocks_column.controls = build_blocks()
            blocks_column.update()

        def build_blocks() -> list[ft.Control]:
            if not grouped:
                return [
                    ft.Container(
                        content=ft.Column(
                            [
                                ft.Icon(ft.Icons.ADD_CHART, size=32, color=TEXT_SECONDARY),
                                ft.Text("Пока нет подходов", weight=ft.FontWeight.W_600),
                                ft.Text(
                                    "Выберите упражнение ниже и добавьте первый сет.", size=12, color=TEXT_SECONDARY
                                ),
                            ],
                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                            spacing=6,
                            tight=True,
                        ),
                        padding=16,
                    )
                ]

            blocks: list[ft.Control] = []
            for exercise_id, items in grouped.items():
                is_open = expanded.get(exercise_id, True)
                header = ft.Container(
                    content=ft.Row(
                        [
                            ft.Column(
                                [
                                    ft.Text(exercise_name(exercise_id), weight=ft.FontWeight.W_600, size=15),
                                    ft.Text(f"Подходов: {len(items)}", size=12, color=TEXT_SECONDARY),
                                ],
                                expand=True,
                                spacing=2,
                            ),
                            AppIconButton(
                                ft.Icons.KEYBOARD_ARROW_UP if is_open else ft.Icons.KEYBOARD_ARROW_DOWN,
                                size=36,
                                on_click=lambda _, value=exercise_id: toggle_expand(value),
                                color=TEXT_SECONDARY,
                                bg="transparent",
                            ),
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    on_click=lambda _, value=exercise_id: toggle_expand(value),
                    ink=True,
                    border_radius=8,
                    padding=ft.Padding.symmetric(horizontal=4, vertical=2),
                )
                group_controls: list[ft.Control] = [header]
                if is_open:
                    if history_cache.get(exercise_id):
                        group_controls.append(ft.Text(history_cache[exercise_id], size=12, color=TEXT_SECONDARY))
                    for item in items:
                        details = [
                            *([f"RIR {item.rir}"] if item.rir is not None else []),
                            *([f"отдых {item.rest_sec} с"] if item.rest_sec is not None else []),
                            f"1RM {item.one_rm:.0f}",
                        ]
                        group_controls.append(
                            AppCard(
                                ft.Row(
                                    [
                                        ft.Column(
                                            [
                                                ft.Row(
                                                    [
                                                        ft.Text(
                                                            f"{item.weight_kg:g} кг × {item.reps}",
                                                            weight=ft.FontWeight.W_600,
                                                        ),
                                                        *([Chip("Разминка")] if item.is_warmup else []),
                                                        *([Chip("PR", SUCCESS, SUCCESS + "26")] if item.is_pr else []),
                                                    ],
                                                    spacing=6,
                                                ),
                                                ft.Text(
                                                    f"Сет {item.set_number} · {' · '.join(details)}",
                                                    size=11,
                                                    color=TEXT_SECONDARY,
                                                ),
                                            ],
                                            expand=True,
                                            spacing=3,
                                        ),
                                        AppIconButton(
                                            ft.Icons.REPLAY,
                                            size=36,
                                            icon_size=18,
                                            tooltip="Повторить подход",
                                            on_click=lambda _, value=item: fill_form(value),
                                        ),
                                    ],
                                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                ),
                                padding=12,
                            )
                        )
                blocks.append(
                    ft.Container(
                        content=ft.Column(group_controls, spacing=8, tight=True),
                        padding=12,
                        border_radius=12,
                        bgcolor=COLORS["bg_tertiary"],
                    )
                )
            return blocks

        async def add_set() -> None:
            exercise_id = selected_exercise.value
            if not exercise_id:
                show_snack(page, "Выберите упражнение", error=True)
                return
            try:
                weight_kg = float((weight.value or "").replace(",", "."))
                reps_count = int(reps.value or "")
                rir_value = int(rir.value) if rir.value else None
                rest_value = int(rest.value) if rest.value else None
            except ValueError:
                show_snack(page, "Вес, повторы, RIR и отдых должны быть числами", error=True)
                return
            if weight_kg < 0 or reps_count < 1:
                show_snack(page, "Вес не может быть отрицательным, повторы — минимум 1", error=True)
                return
            if rir_value is not None and not 0 <= rir_value <= 10:
                show_snack(page, "RIR должен быть от 0 до 10", error=True)
                return
            if rest_value is not None and rest_value < 0:
                show_snack(page, "Отдых не может быть отрицательным", error=True)
                return

            try:
                existing = grouped.get(exercise_id, [])
                order = next((i for i, key in enumerate(grouped) if key == exercise_id), len(grouped))
                created = await api.create_workout_set(
                    workout.id,
                    {
                        "exercise_id": exercise_id,
                        "order": order,
                        "set_number": len(existing) + 1,
                        "weight_kg": weight_kg,
                        "reps": reps_count,
                        "rir": rir_value,
                        "rest_sec": rest_value,
                        "is_warmup": bool(warmup.value),
                    },
                )
                grouped.setdefault(exercise_id, []).append(created)
                expanded[exercise_id] = True
                if exercise_id not in history_cache:
                    history_cache[exercise_id] = await last_session_text(exercise_id, workout.id) or ""
                blocks_column.controls = build_blocks()
                blocks_column.update()
                show_snack(page, "Сет сохранён" + (" · Новый рекорд!" if created.is_pr else ""))
            except ApiError as exc:
                show_snack(page, str(exc), error=True)

        blocks_column.controls = build_blocks()
        set_button = PrimaryButton(
            "Добавить сет", icon=ft.Icons.ADD, on_click=lambda _: submit_task(page, set_button, add_set), expand=True
        )
        session_controls: list[ft.Control] = [
            section_title(workout.name),
            blocks_column,
            ft.Divider(),
            ft.Text("Добавить сет", size=16, weight=ft.FontWeight.W_600),
            ft.Row([selected_exercise]),
            ft.Row([step_field(weight, 2.5), step_field(reps, 1, is_int=True)], wrap=True, spacing=8, run_spacing=8),
            last_hint,
            ft.Row([rir, rest], wrap=True),
            warmup,
            set_button,
        ]
        return AppCard(ft.Column(session_controls, spacing=10, tight=True))

    load_screen(page, build, root)
    return root
