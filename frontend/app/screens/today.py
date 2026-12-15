from collections.abc import Callable
from datetime import date, timedelta

import flet as ft

from app.api_client import ApiClient, ApiError
from app.api_types import DayProtocolItem
from app.components.buttons import PrimaryButton
from app.components.card import AppCard, section_title
from app.components.chips import Chip
from app.components.circular_progress import CircularProgress
from app.components.inputs import AppCheckbox
from app.components.progress import ProgressBar
from app.theme import ACCENT, COLORS, SUCCESS, TEXT_SECONDARY, TEXT_TERTIARY, WARNING
from app.utils.async_loader import load_screen
from app.utils.constants import goals_for
from app.utils.feedback import show_snack

WEEKDAYS = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]


def today_screen(page: ft.Page, api: ApiClient, navigate: Callable[[int], None]) -> ft.Control:
    root = ft.ListView(expand=True, spacing=12, padding=16)

    async def build() -> list[ft.Control]:
        try:
            data = await api.get_day_today()
        except ApiError as exc:
            return [ft.Container(content=ft.Text(str(exc)), padding=24)]

        day = data.day
        today = date.fromisoformat(day.date)
        day_type = day.day_type or "training"
        goals = goals_for(day_type)
        controls: list[ft.Control] = []

        progress = CircularProgress(day.completion_pct, size=80, stroke=8, gradient=True)
        closed_chip = Chip("День закрыт", SUCCESS, SUCCESS + "33") if day.closed else None
        header = AppCard(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Column(
                                [
                                    ft.Text("Сегодня", size=24, weight=ft.FontWeight.BOLD),
                                    ft.Text(f"{WEEKDAYS[today.weekday()]} · {day_type}", color=TEXT_SECONDARY),
                                ],
                                expand=True,
                            ),
                            ft.Column(
                                [
                                    ft.Text(
                                        today.strftime("%d.%m.%Y").upper(),
                                        size=11,
                                        color=TEXT_TERTIARY,
                                        text_align=ft.TextAlign.RIGHT,
                                    ),
                                    progress,
                                ],
                                horizontal_alignment=ft.CrossAxisAlignment.END,
                                spacing=8,
                                tight=True,
                            ),
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    *([closed_chip] if closed_chip else []),
                ],
                spacing=10,
                tight=True,
            )
        )
        controls.append(header)

        metric = data.metric

        def metric_value(key: str) -> str | float | int | None:
            return metric.get(key) if metric else None

        try:
            history = await api.list_body_metrics(
                date_from=(today - timedelta(days=30)).isoformat(), date_to=today.isoformat()
            )
            weights = [item for item in history if item.weight_kg]
            weight_delta = round(weights[-1].weight_kg - weights[-2].weight_kg, 1) if len(weights) > 1 else None
        except ApiError:
            weight_delta = None

        metric_defs = [
            ("Вес", "weight_kg", "кг"),
            ("Сон", "sleep_hours", "ч"),
            ("Энергия", "energy", "/10"),
            ("Аппетит", "appetite", "/10"),
            ("Настроение", "mood", "/10"),
            ("Самочувствие", "wellbeing", "/10"),
        ]

        def show_metric_sheet(label: str, key: str, unit: str) -> None:
            initial = metric_value(key)
            if initial is None:
                initial = 70 if key == "weight_kg" else 7
            numeric = ft.TextField(
                value=str(initial), label=f"{label}, {unit}", keyboard_type=ft.KeyboardType.NUMBER, expand=True
            )
            scale = key in {"energy", "appetite", "mood", "wellbeing", "sleep_quality"}
            slider = (
                ft.Slider(
                    min=1,
                    max=10,
                    divisions=9,
                    value=float(initial),
                    label="{value}",
                    on_change=lambda _: sync_from_slider(),
                )
                if scale
                else None
            )

            def sync_from_slider() -> None:
                if slider:
                    numeric.value = str(round(slider.value or 1))
                    numeric.update()

            def sync_from_field(_: ft.Event[ft.TextField]) -> None:
                if slider:
                    try:
                        slider.value = float(numeric.value or 1)
                        slider.update()
                    except ValueError:
                        pass

            numeric.on_change = sync_from_field

            async def do_save(_: ft.Event[ft.Button]) -> None:
                try:
                    payload = {
                        "date": day.date,
                        "weight_kg": float(metric_value("weight_kg") or 70),
                        key: float(numeric.value or 0),
                    }
                    if scale:
                        payload[key] = int(max(1, min(10, float(numeric.value or 1))))
                    await api.save_body_metric(payload)
                    page.pop_dialog()
                    show_snack(page, "Метрика сохранена")
                    navigate(0)
                except (TypeError, ValueError, ApiError) as exc:
                    show_snack(page, str(exc), error=True)

            sheet = ft.BottomSheet(
                ft.Container(
                    content=ft.Column(
                        [
                            ft.Text(f"Отметить: {label}", size=20, weight=ft.FontWeight.BOLD),
                            numeric,
                            *([slider] if slider else []),
                            ft.FilledButton("Сохранить", on_click=lambda e: page.run_task(do_save, e), height=48),
                        ],
                        tight=True,
                    ),
                    padding=20,
                )
            )
            page.show_dialog(sheet)

        metric_tiles: list[ft.Control] = []
        for label, key, unit in metric_defs:
            value = metric_value(key)
            shown = "—" if value is None else f"{value}{unit}"
            extras: list[ft.Control] = []
            if key == "weight_kg" and weight_delta is not None:
                color = SUCCESS if weight_delta <= 0 else WARNING
                extras.append(ft.Text(f"{weight_delta:+.1f} кг", size=11, color=color))
            metric_tiles.append(
                ft.Container(
                    content=ft.Column(
                        [
                            ft.Text(label, color=TEXT_SECONDARY, size=12),
                            ft.Text(shown, size=17, weight=ft.FontWeight.W_600),
                            *extras,
                        ],
                        tight=True,
                    ),
                    padding=12,
                    width=120,
                    height=100,
                    border_radius=12,
                    bgcolor=COLORS["bg_tertiary"],
                    on_click=lambda e, a=label, b=key, c=unit: show_metric_sheet(a, b, c),
                    ink=True,
                )
            )
        controls.append(ft.Column([section_title("Метрики"), ft.Row(metric_tiles, scroll=ft.ScrollMode.AUTO)]))

        nutrition = data.nutrition
        labels = [
            ("Ккал", "kcal"),
            ("Белки", "protein_g"),
            ("Жиры", "fat_g"),
            ("Углеводы", "carbs_g"),
            ("Клетчатка", "fiber_g"),
            ("Вода", "water_ml"),
        ]
        bars: list[ft.Control] = []
        for label, key in labels:
            current = nutrition.get(key) or 0
            goal = goals[key]
            unit = "мл" if key == "water_ml" else "г" if key != "kcal" else ""
            bars.append(
                ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Text(label, size=12),
                                ft.Text(
                                    f"{current:.0f}/{goal:.0f} {unit}".strip(),
                                    size=12,
                                    color=WARNING if current > goal else TEXT_SECONDARY,
                                    expand=True,
                                    text_align=ft.TextAlign.RIGHT,
                                ),
                            ]
                        ),
                        ProgressBar(current, goal, over_color=(WARNING if current > goal else ACCENT)),
                    ],
                    spacing=3,
                )
            )
        controls.append(
            AppCard(
                ft.Column(
                    [section_title("Питание", ft.TextButton("Открыть", on_click=lambda _: navigate(2))), *bars],
                    spacing=10,
                    tight=True,
                ),
                onTap=lambda _: navigate(2),
            )
        )

        protocol_rows: list[ft.Control] = []
        for item in data.protocol:

            async def quick_log(_: ft.Event[ft.IconButton], protocol_item: DayProtocolItem = item) -> None:
                try:
                    await api.log_dose(protocol_item.id)
                    show_snack(page, "Приём отмечен")
                    navigate(0)
                except ApiError as exc:
                    show_snack(page, str(exc), error=True)

            time_text = ", ".join(value[:5] for value in item.schedule_times) or "в течение дня"
            protocol_rows.append(
                ft.Row(
                    [
                        ft.Column(
                            [
                                ft.Text(item.name, weight=ft.FontWeight.W_500),
                                ft.Text(
                                    f"{time_text} · {item.planned_dose_value} {item.planned_dose_unit}",
                                    size=12,
                                    color=TEXT_SECONDARY,
                                ),
                            ],
                            expand=True,
                        ),
                        Chip(
                            "Принято" if item.taken else "Ожидается",
                            SUCCESS if item.taken else WARNING,
                            (SUCCESS + "33") if item.taken else (WARNING + "22"),
                        ),
                        ft.IconButton(
                            ft.Icons.DONE,
                            icon_color=ACCENT,
                            tooltip="Отметить",
                            on_click=lambda e, pi=item: page.run_task(quick_log, e, pi),
                        ),
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                )
            )
        controls.append(
            AppCard(
                ft.Column(
                    [
                        section_title("Протокол", ft.TextButton("Все", on_click=lambda _: navigate(3))),
                        *(protocol_rows or [ft.Text("Нет обязательных приёмов", color=TEXT_SECONDARY)]),
                    ],
                    spacing=10,
                    tight=True,
                )
            )
        )

        check_active = AppCheckbox(False, lambda _value: None, "Активность выполнена")
        steps = ft.TextField(label="Шаги", keyboard_type=ft.KeyboardType.NUMBER, value="")
        wake = ft.TextField(label="Подъём (HH:MM)", value="")
        comment = ft.TextField(label="Комментарий к дню", multiline=True, min_lines=1, max_lines=2)
        stress = ft.Slider(min=1, max=10, divisions=9, value=5, label="Стресс: {value}")
        controls.append(
            AppCard(
                ft.Column(
                    [section_title("Ежедневные проверки"), check_active, steps, wake, comment, stress],
                    spacing=10,
                    tight=True,
                )
            )
        )

        def close_day(_: ft.Event[ft.Button]) -> None:
            if day.closed:
                show_snack(page, "День уже закрыт", error=True)
                return
            uncompleted = data.uncompleted
            labels = list(uncompleted.protocol)
            if uncompleted.workout:
                labels.append("Тренировка")
            if uncompleted.nutrition:
                labels.append("Питание")
            if uncompleted.metrics:
                labels.append("Метрики")
            reason = ft.TextField(label="Причина (необязательно)", multiline=True)

            async def confirm(_: ft.Event[ft.Button]) -> None:
                try:
                    await api.close_day(day.date, reason=reason.value or None)
                    page.pop_dialog()
                    show_snack(page, "День закрыт")
                    navigate(0)
                except ApiError as exc:
                    show_snack(page, str(exc), error=True)

            actions: list[ft.Control] = [
                ft.TextButton("Отмена", on_click=lambda _: page.pop_dialog()),
                ft.FilledButton("Закрыть", on_click=lambda e: page.run_task(confirm, e)),
            ]
            dialog = ft.AlertDialog(
                title=ft.Text("Закрыть день?"),
                content=ft.Column(
                    [
                        ft.Text(f"Выполнение: {day.completion_pct}%", weight=ft.FontWeight.W_600),
                        ft.Text(
                            "Незавершено: " + (", ".join(labels) if labels else "всё выполнено"), color=TEXT_SECONDARY
                        ),
                        reason,
                    ],
                    tight=True,
                    scroll=ft.ScrollMode.AUTO,
                ),
                actions=actions,
            )
            page.show_dialog(dialog)

        controls.append(
            PrimaryButton(
                "Закрыть день" if not day.closed else "День закрыт ✓",
                icon=ft.Icons.LOCK,
                on_click=close_day,
                disabled=day.closed,
            )
        )
        return controls

    load_screen(page, build, root)
    return root
