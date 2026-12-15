"""iOS-style buttons: filled primary, ghost secondary, round icon button.

Material 3 is the rendering base (per project decision); ripple is the built-in
tap feedback. On top of it we add an iOS-style opacity press (dim to 0.7 on
tap, restore after a short delay) plus a desktop hover dim. Buttons take
`content=` (not `text=`), and the unified ft.Button is used for the primary
style.
"""

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import suppress

import flet as ft

from app.theme import ACCENT, BORDER, COLORS, TEXT

RADII_MD = 12  # buttons and inputs
PRESS_OPACITY = 0.7
HOVER_OPACITY = 0.85
RESTORE_DELAY = 0.12

# См. frontend/COMPAT.md: RoundedRectangleBorder radius keyword


def _btn_shape() -> ft.RoundedRectangleBorder:
    return ft.RoundedRectangleBorder(radius=RADII_MD)


def _page_or_none(control: ft.Control) -> ft.Page | None:
    try:
        return control.page
    except RuntimeError:
        return None


def _safe_update(control: ft.Control) -> None:
    """Update a control that may already be detached (never raise here)."""
    with suppress(RuntimeError):
        control.update()


def submit_task(page: ft.Page, button: ft.Button, action: Callable[[], Awaitable[None]]) -> None:
    """Run an async submit once, keeping the button disabled until it finishes."""

    async def _run() -> None:
        try:
            await action()
        finally:
            button.disabled = False
            _safe_update(button)

    if button.disabled:
        return
    button.disabled = True
    _safe_update(button)
    page.run_task(_run)


def _pressable[T: (ft.Button, ft.OutlinedButton, ft.IconButton)](
    on_click: Callable[[ft.Event[T]], object],
    build: Callable[[Callable[[ft.Event[T]], None], Callable[[ft.Event[T]], None]], T],
) -> T:
    """Wire opacity press feedback + desktop hover onto any button control."""

    def press(e: ft.Event[T]) -> None:
        button.opacity = PRESS_OPACITY
        _safe_update(button)

        async def restore() -> None:
            await asyncio.sleep(RESTORE_DELAY)
            button.opacity = 1.0
            _safe_update(button)

        page = _page_or_none(button)
        if page is not None:
            page.run_task(restore)
        else:
            button.opacity = 1.0
        on_click(e)

    def hover(e: ft.Event[T]) -> None:
        button.opacity = HOVER_OPACITY if e.data == "true" else 1.0
        _safe_update(button)

    button = build(press, hover)
    button.animate_opacity = 200
    return button


def PrimaryButton(
    text: str,
    on_click: Callable[[ft.Event[ft.Button]], object],
    expand: bool = False,
    icon: ft.IconData | None = None,
    height: int = 52,
    disabled: bool = False,
) -> ft.Button:
    return _pressable(
        on_click,
        lambda press, hover: ft.Button(
            content=text,
            icon=icon,
            expand=expand,
            height=height,
            disabled=disabled,
            on_click=press,
            on_hover=hover,
            style=ft.ButtonStyle(
                bgcolor=ACCENT,
                color=COLORS["bg_primary"],
                shape=_btn_shape(),
                text_style=ft.TextStyle(size=15, weight=ft.FontWeight.W_600),
                padding=ft.Padding.symmetric(horizontal=20, vertical=0),
            ),
        ),
    )


def SecondaryButton(
    text: str,
    on_click: Callable[[ft.Event[ft.OutlinedButton]], object],
    icon: ft.IconData | None = None,
    expand: bool = False,
    height: int = 48,
) -> ft.OutlinedButton:
    return _pressable(
        on_click,
        lambda press, hover: ft.OutlinedButton(
            content=text,
            icon=icon,
            expand=expand,
            height=height,
            on_click=press,
            on_hover=hover,
            style=ft.ButtonStyle(
                color=TEXT,
                side=ft.BorderSide(1, BORDER),
                shape=_btn_shape(),
                text_style=ft.TextStyle(size=15, weight=ft.FontWeight.W_500),
                padding=ft.Padding.symmetric(horizontal=16, vertical=0),
            ),
        ),
    )


def IconButton(
    icon: ft.IconData,
    on_click: Callable[[ft.Event[ft.IconButton]], object],
    size: int = 44,
    bg: str = COLORS["bg_tertiary"],
    color: str = TEXT,
    icon_size: int = 20,
    tooltip: str | None = None,
    disabled: bool = False,
) -> ft.IconButton:
    """Round icon button; 44 dp default matches the Apple HIG minimum."""
    return _pressable(
        on_click,
        lambda press, hover: ft.IconButton(
            icon=icon,
            icon_size=icon_size,
            icon_color=color,
            width=size,
            height=size,
            tooltip=tooltip,
            disabled=disabled,
            on_click=press,
            on_hover=hover,
            style=ft.ButtonStyle(
                shape=ft.CircleBorder(),
                bgcolor=bg,
                padding=0,
            ),
        ),
    )


AppIconButton = IconButton
