import asyncio
from collections.abc import Callable
from contextlib import suppress
from datetime import date, timedelta

import flet as ft

from app.api_client import ApiClient, ApiError
from app.api_types import BodyMetric, DayProtocolItem, JsonValue
from app.components.buttons import IconButton, PrimaryButton, submit_task
from app.components.card import AppCard, section_title
from app.components.chips import Chip
from app.components.circular_progress import CircularProgress
from app.components.inputs import AppTextField
from app.components.progress import ProgressBar
from app.theme import ACCENT, COLORS, SUCCESS, TEXT_SECONDARY, TEXT_TERTIARY, WARNING
from app.utils.async_loader import load_screen
from app.utils.constants import goals_for
from app.utils.feedback import show_snack

WEEKDAYS = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]


def _parse_float(raw: str | None) -> float | None:
    text = (raw or "").strip().replace(",", ".")
    if not text:
        return None
    return float(text)


def _resolve_weight(
    page: ft.Page, key: str, value: float, raw_weight: str | None, current_metric: BodyMetric | None
) -> float | None:
    try:
        if key == "weight_kg":
            return float(value)
        if raw_weight is not None:
            weight = _parse_float(raw_weight) or 0.0
        elif current_metric is not None:
            weight = float(current_metric.weight_kg)
        else:
            weight = 0.0
    except ValueError:
        show_snack(page, "Вес должен быть числом", error=True)
        return None
    if weight <= 0:
        show_snack(page, "Укажите корректный вес тела", error=True)
        return None
    return weight


def _metric_payload(
    page: ft.Page,
    day_date: str,
    label: str,
    key: str,
    raw_value: str | None,
    raw_weight: str | None,
    current_metric: BodyMetric | None,
) -> dict[str, JsonValue] | None:
    """Build a full BodyMetricIn payload so unset fields are not wiped by the backend."""
    scale = key in {"energy", "appetite", "mood", "wellbeing", "sleep_quality"}
    try:
        parsed = _parse_float(raw_value)
    except ValueError:
        show_snack(page, "Введите число через точку или запятую", error=True)
        return None
    if parsed is None:
        show_snack(page, f"Введите значение: {label.lower()}", error=True)
        return None
    if scale and not 1 <= parsed <= 10:
        show_snack(page, "Оценка должна быть от 1 до 10", error=True)
        return None
    if not scale and (parsed <= 0 or (key == "sleep_hours" and parsed > 24)):
        show_snack(page, "Проверьте значение метрики", error=True)
        return None
    value: float | int = round(parsed) if scale else parsed
    weight_kg = _resolve_weight(page, key, value, raw_weight, current_metric)
    if weight_kg is None:
        return None
    payload: dict[str, JsonValue] = {
        "date": day_date,
        "weight_kg": weight_kg,
        "sleep_hours": current_metric.sleep_hours if current_metric else None,
        "sleep_quality": current_metric.sleep_quality if current_metric else None,
        "wellbeing": current_metric.wellbeing if current_metric else None,
        "energy": current_metric.energy if current_metric else None,
        "appetite": current_metric.appetite if current_metric else None,
        "mood": current_metric.mood if current_metric else None,
    }
    payload[key] = value
    return payload


def today_screen(page: ft.Page, api: ApiClient, navigate: Callable[[int], None]) -> ft.Control:
    root = ft.ListView(expand=True, spacing=12, padding=16)

    async def build() -> list[ft.Control]:
        today = date.today()
        data, history = await asyncio.gather(
            api.get_day_today(),
            api.list_body_metrics(date_from=(today - timedelta(days=30)).isoformat(), date_to=today.isoformat()),
            return_exceptions=True,
        )
        if isinstance(data, BaseException):
            raise data

        day = data.day
        day_type = day.day_type or "training"
        goals = goals_for(day_type)
        controls: list[ft.Control] = []

        progress = CircularProgress(day.completion_pct, size=80, stroke=8, gradient=True)

        async def refresh_completion() -> None:
            with suppress(ApiError):
                fresh = await api.get_day_today()
                day.completion_pct = fresh.day.completion_pct
                day.closed = fresh.day.closed
                data.uncompleted = fresh.uncompleted
                data.protocol = fresh.protocol
                progress.set_value(fresh.day.completion_pct)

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

        weights = [item for item in history if item.weight_kg] if isinstance(history, list) else []
        weight_delta = round(weights[-1].weight_kg - weights[-2].weight_kg, 1) if len(weights) > 1 else None

        def metric_value(key: str) -> float | int | str | None:
            return data.metric.get(key) if data.metric else None

        metric_defs = [
            ("Вес", "weight_kg", "кг"),
            ("Сон", "sleep_hours", "ч"),
            ("Энергия", "energy", "/10"),
            ("Аппетит", "appetite", "/10"),
            ("Настроение", "mood", "/10"),
            ("Самочувствие", "wellbeing", "/10"),
        ]
        tile_texts: dict[str, ft.Text] = {}

        def show_metric_sheet(label: str, key: str, unit: str) -> None:
            initial = metric_value(key)
            scale = key in {"energy", "appetite", "mood", "wellbeing", "sleep_quality"}
            numeric = AppTextField(
                f"{label}, {unit}",
                value="" if initial is None else str(initial),
                keyboard_type=ft.KeyboardType.NUMBER,
                hint="Оценка от 1 до 10" if scale else "",
            )
            weight_input = (
                AppTextField("Вес тела, кг", keyboard_type=ft.KeyboardType.NUMBER, hint="Нужен для сохранения метрики")
                if key != "weight_kg" and not metric_value("weight_kg")
                else None
            )
            slider = (
                ft.Slider(
                    min=1,
                    max=10,
                    divisions=9,
                    value=float(initial) if isinstance(initial, (int, float)) else 7.0,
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
                        slider.value = max(1.0, min(10.0, float((numeric.value or "").replace(",", "."))))
                        slider.update()
                    except ValueError:
                        pass

            numeric.on_change = sync_from_field

            async def do_save() -> None:
                payload = _metric_payload(
                    page,
                    day.date,
                    label,
                    key,
                    numeric.value,
                    weight_input.value if weight_input else None,
                    data.metric,
                )
                if payload is None:
                    return
                try:
                    saved = await api.save_body_metric(payload)
                    data.metric = saved
                    for _tile_label, tile_key, tile_unit in metric_defs:
                        saved_value = saved.get(tile_key)
                        tile_texts[tile_key].value = "—" if saved_value is None else f"{saved_value}{tile_unit}"
                    for text in tile_texts.values():
                        text.update()
                    page.pop_dialog()
                    show_snack(page, "Метрика сохранена")
                    await refresh_completion()
                except ApiError as exc:
                    show_snack(page, str(exc), error=True)

            save_button = PrimaryButton("Сохранить", on_click=lambda _: submit_task(page, save_button, do_save))
            sheet = ft.BottomSheet(
                ft.Container(
                    content=ft.Column(
                        [
                            ft.Text(f"Отметить: {label}", size=20, weight=ft.FontWeight.BOLD),
                            numeric,
                            *([slider] if slider else []),
                            *([weight_input] if weight_input else []),
                            save_button,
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
            tile_value = ft.Text(shown, size=17, weight=ft.FontWeight.W_600)
            tile_texts[key] = tile_value
            extras: list[ft.Control] = []
            if key == "weight_kg" and weight_delta is not None:
                color = SUCCESS if weight_delta <= 0 else WARNING
                extras.append(ft.Text(f"{weight_delta:+.1f} кг за 30 дн.", size=11, color=color))
            metric_tiles.append(
                ft.Container(
                    content=ft.Column(
                        [
                            ft.Text(label, color=TEXT_SECONDARY, size=12),
                            tile_value,
                            *extras,
                        ],
                        tight=True,
                    ),
                    padding=12,
                    width=124,
                    height=96,
                    border_radius=12,
                    bgcolor=COLORS["bg_tertiary"],
                    on_click=lambda _, a=label, b=key, c=unit: show_metric_sheet(a, b, c),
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

            def mark_taken(row_chip: ft.Container, button: ft.IconButton, protocol_item: DayProtocolItem) -> None:
                protocol_item.taken = True
                if protocol_item.name in data.uncompleted.protocol:
                    data.uncompleted.protocol.remove(protocol_item.name)
                chip_text = row_chip.content
                if isinstance(chip_text, ft.Text):
                    chip_text.value = "Принято"
                    chip_text.color = SUCCESS
                row_chip.bgcolor = SUCCESS + "33"
                button.icon = ft.Icons.CHECK_CIRCLE
                button.icon_color = SUCCESS
                button.tooltip = "Уже принято"
                button.disabled = True
                row_chip.update()
                button.update()

            async def quick_log(
                event: ft.Event[ft.IconButton],
                protocol_item: DayProtocolItem = item,
                row_chip: ft.Container | None = None,
            ) -> None:
                button = event.control
                if protocol_item.taken or button.disabled or row_chip is None:
                    return
                button.disabled = True
                button.update()
                try:
                    await api.log_dose(protocol_item.id)
                    mark_taken(row_chip, button, protocol_item)
                    show_snack(page, "Приём отмечен")
                    await refresh_completion()
                except ApiError as exc:
                    if exc.status == 409:
                        mark_taken(row_chip, button, protocol_item)
                    else:
                        button.disabled = False
                        button.update()
                    show_snack(page, str(exc), error=True)

            time_text = ", ".join(value[:5] for value in item.schedule_times) or "в течение дня"
            status_chip = Chip(
                "Принято" if item.taken else "Ожидается",
                SUCCESS if item.taken else WARNING,
                (SUCCESS + "33") if item.taken else (WARNING + "22"),
            )
            log_button = IconButton(
                ft.Icons.CHECK_CIRCLE if item.taken else ft.Icons.DONE,
                color=SUCCESS if item.taken else ACCENT,
                size=40,
                bg="transparent",
                on_click=lambda e, pi=item, chip=status_chip: page.run_task(quick_log, e, pi, chip),
            )
            log_button.tooltip = "Уже принято" if item.taken else "Отметить"
            log_button.disabled = item.taken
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
                        status_chip,
                        log_button,
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                )
            )
        controls.append(
            AppCard(
                ft.Column(
                    [
                        section_title("Протокол", ft.TextButton("Все", on_click=lambda _: navigate(3))),
                        *(protocol_rows or [ft.Text("Нет обязательных приёмов на сегодня", color=TEXT_SECONDARY)]),
                    ],
                    spacing=10,
                    tight=True,
                )
            )
        )

        close_button: ft.Button | None = None

        def close_day(_: ft.Event[ft.Button]) -> None:
            if day.closed:
                show_snack(page, "День уже закрыт", error=True)
                return
            uncompleted = data.uncompleted
            missing = list(uncompleted.protocol)
            if uncompleted.workout:
                missing.append("Тренировка")
            if uncompleted.nutrition:
                missing.append("Питание")
            if uncompleted.metrics:
                missing.append("Метрики")
            reason = AppTextField("Причина (необязательно)")

            async def confirm() -> None:
                try:
                    await api.close_day(day.date, reason=reason.value or None)
                    day.closed = True
                    if close_button is not None:
                        close_button.disabled = True
                        close_button.content = "День закрыт ✓"
                        close_button.update()
                    page.pop_dialog()
                    show_snack(page, "День закрыт")
                    navigate(0)
                except ApiError as exc:
                    show_snack(page, str(exc), error=True)

            confirm_button = PrimaryButton("Закрыть", on_click=lambda _: submit_task(page, confirm_button, confirm))
            dialog = ft.AlertDialog(
                title=ft.Text("Закрыть день?"),
                content=ft.Column(
                    [
                        ft.Text(f"Выполнение: {day.completion_pct}%", weight=ft.FontWeight.W_600),
                        ft.Text(
                            "Незавершено: " + (", ".join(missing) if missing else "всё выполнено"), color=TEXT_SECONDARY
                        ),
                        reason,
                    ],
                    tight=True,
                    scroll=ft.ScrollMode.AUTO,
                ),
                actions=[ft.TextButton("Отмена", on_click=lambda _: page.pop_dialog()), confirm_button],
            )
            page.show_dialog(dialog)

        close_button = PrimaryButton(
            "Закрыть день" if not day.closed else "День закрыт ✓",
            icon=ft.Icons.LOCK,
            on_click=close_day,
            disabled=day.closed,
        )
        controls.append(close_button)
        return controls

    load_screen(page, build, root)
    return root
