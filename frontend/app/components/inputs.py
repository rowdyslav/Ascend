"""iOS-style form controls: text field (52 dp) and large touch-friendly checkbox."""

from collections.abc import Callable

import flet as ft

from app.theme import ACCENT, BORDER, COLORS, TEXT, TEXT_SECONDARY, TOUCH_TARGET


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
