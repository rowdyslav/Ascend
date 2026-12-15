"""iOS-style form controls: text field (52 dp) and large touch-friendly checkbox."""

import calendar
from collections.abc import Callable
from datetime import date, time, timedelta

import flet as ft

from app.theme import ACCENT, BORDER, COLORS, ERROR, TEXT, TEXT_SECONDARY, TOUCH_TARGET
from app.utils.constants import MONTHS_RU


def AppTextField(
    label: str,
    value: str = "",
    keyboard_type: ft.KeyboardType = ft.KeyboardType.TEXT,
    hint: str = "",
    on_change: Callable[[ft.Event[ft.TextField]], None] | None = None,
    on_submit: Callable[[ft.Event[ft.TextField]], None] | None = None,
    autofocus: bool = False,
) -> ft.TextField:
    """Fixed-height (52 dp) iOS-style text field.

    Never expands — keeps layouts stable when the on-screen keyboard appears.
    """
    return ft.TextField(
        label=label,
        value=value,
        hint_text=hint,
        keyboard_type=keyboard_type,
        on_change=on_change,
        on_submit=on_submit,
        autofocus=autofocus,
        border={
            ft.ControlState.DEFAULT: ft.OutlineInputBorder(
                border_radius=12,
                side=ft.BorderSide(1, BORDER),
            ),
            ft.ControlState.FOCUSED: ft.OutlineInputBorder(
                border_radius=12,
                side=ft.BorderSide(2, ACCENT),
            ),
        },
        cursor_color=ACCENT,
        color=TEXT,
        label_style=ft.TextStyle(color=TEXT_SECONDARY, size=13),
        text_size=16,
        content_padding=ft.Padding.symmetric(horizontal=16, vertical=12),
        bgcolor=COLORS["bg_tertiary"],
        height=52,
    )


def AppCheckbox(value: bool, on_change: Callable[[bool], None], label: str = "") -> ft.Container:
    """28x28 custom checkbox with a 48 dp tap area.

    Whole row is tappable. Self-contained: toggles its own visuals and reports
    the new value.
    """
    state = {"value": bool(value)}
    icon = ft.Icon(
        ft.Icons.CHECK,
        size=18,
        color=COLORS["bg_primary"] if state["value"] else "transparent",
    )
    box = ft.Container(
        content=icon,
        width=28,
        height=28,
        border_radius=8,
        bgcolor=ACCENT if state["value"] else "transparent",
        border=ft.Border.all(2, ACCENT if state["value"] else BORDER),
        animate_scale=100,
    )

    def toggle(_: ft.Event[ft.Container]) -> None:
        state["value"] = not state["value"]
        box.bgcolor = ACCENT if state["value"] else "transparent"
        box.border = ft.Border.all(2, ACCENT if state["value"] else BORDER)
        icon.color = COLORS["bg_primary"] if state["value"] else "transparent"
        box.update()
        on_change(state["value"])

    row = ft.Row(
        [box, *([ft.Text(label, size=15, color=TEXT)] if label else [])],
        spacing=12,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
    return ft.Container(
        content=row,
        on_click=toggle,
        height=TOUCH_TARGET,
        padding=ft.Padding.symmetric(vertical=6),
        alignment=ft.Alignment.CENTER_LEFT,
    )


def pick_date(
    page: ft.Page,
    initial: date,
    on_pick: Callable[[date], None],
    *,
    last_date: date | None = None,
) -> None:
    """Timezone-exact day/month/year picker (ft.DatePicker loses browser TZ)."""
    max_allowed = last_date or (date.today() + timedelta(days=365))
    first_year = min(2020, initial.year)
    last_year = max(max_allowed.year, initial.year)

    compact_padding = ft.Padding.symmetric(horizontal=8, vertical=8)
    day_dropdown = ft.Dropdown(
        label="День",
        value=str(initial.day),
        width=80,
        height=44,
        dense=True,
        text_size=14,
        content_padding=compact_padding,
        options=[ft.dropdown.Option(str(d)) for d in range(1, 32)],
    )
    month_dropdown = ft.Dropdown(
        label="Месяц",
        value=str(initial.month),
        width=126,
        height=44,
        dense=True,
        text_size=14,
        content_padding=compact_padding,
        options=[ft.dropdown.Option(str(m), MONTHS_RU[m - 1]) for m in range(1, 13)],
    )
    year_dropdown = ft.Dropdown(
        label="Год",
        value=str(initial.year),
        width=94,
        height=44,
        dense=True,
        text_size=14,
        content_padding=compact_padding,
        options=[ft.dropdown.Option(str(y)) for y in range(first_year, last_year + 1)],
    )
    error_text = ft.Text("", size=12, color=ERROR, visible=False)
    days_state = {"max_day": 31}

    def rebuild_days() -> None:
        if not (month_dropdown.value and year_dropdown.value):
            return
        max_day = calendar.monthrange(int(year_dropdown.value), int(month_dropdown.value))[1]
        if max_day != days_state["max_day"]:
            days_state["max_day"] = max_day
            day_dropdown.options = [ft.dropdown.Option(str(d)) for d in range(1, max_day + 1)]
        if int(day_dropdown.value or "1") > max_day:
            day_dropdown.value = str(max_day)

    def sync_days(_: ft.Event[ft.Dropdown]) -> None:
        rebuild_days()
        day_dropdown.update()

    def confirm(_: ft.Event[ft.Button]) -> None:
        if not (day_dropdown.value and month_dropdown.value and year_dropdown.value):
            error_text.value = "Выберите день, месяц и год"
            error_text.visible = True
            error_text.update()
            return
        picked = date(int(year_dropdown.value), int(month_dropdown.value), int(day_dropdown.value))
        if picked > max_allowed:
            error_text.value = f"Дата не может быть позже {max_allowed.strftime('%d.%m.%Y')}"
            error_text.visible = True
            error_text.update()
            return
        page.pop_dialog()
        on_pick(picked)

    month_dropdown.on_select = sync_days
    year_dropdown.on_select = sync_days
    rebuild_days()
    page.show_dialog(
        ft.AlertDialog(
            title=ft.Text("Выберите дату"),
            inset_padding=ft.Padding.symmetric(horizontal=12, vertical=24),
            content_padding=ft.Padding.only(left=12, right=12, top=16, bottom=8),
            content=ft.Column(
                [
                    ft.Row([day_dropdown, month_dropdown, year_dropdown], spacing=4),
                    error_text,
                ],
                tight=True,
                spacing=8,
            ),
            actions=[
                ft.TextButton("Отмена", on_click=lambda _: page.pop_dialog()),
                ft.FilledButton("Выбрать", height=44, on_click=confirm),
            ],
        )
    )


def pick_time(page: ft.Page, initial: time, on_pick: Callable[[time], None]) -> None:
    def on_change(event: ft.Event[ft.TimePicker]) -> None:
        if event.control.value is not None:
            on_pick(event.control.value)

    page.show_dialog(
        ft.TimePicker(
            value=initial,
            hour_format=ft.TimePickerHourFormat.H24,
            locale=ft.Locale("ru", "RU"),
            hour_label_text="Часы",
            minute_label_text="Минуты",
            help_text="Выберите время",
            cancel_text="Отмена",
            confirm_text="OK",
            on_change=on_change,
        )
    )
