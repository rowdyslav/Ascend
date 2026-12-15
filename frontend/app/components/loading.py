"""Loading overlay: semi-transparent scrim + centered spinner.

Pushed onto `page.overlay` it acts as a global "spinner over the screen" while
async API calls are in flight. Use it together with `page.run_task(...)` so the
overlay animates without blocking the event loop.
"""

from collections.abc import Callable

import flet as ft

from app.components.buttons import SecondaryButton
from app.theme import ACCENT, COLORS, ERROR, TEXT_SECONDARY


class LoadingOverlay(ft.Container):
    def __init__(self, label: str = "Загрузка…") -> None:
        controls: list[ft.Control] = [
            ft.ProgressRing(width=48, height=48, stroke_width=4, color=ACCENT),
            ft.Text(label, size=13, color=TEXT_SECONDARY),
        ]
        super().__init__(
            content=ft.Column(
                controls,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=12,
                tight=True,
            ),
            bgcolor="#99000000",
            alignment=ft.Alignment.CENTER,
            left=0,
            top=0,
            right=0,
            bottom=0,
        )


def show_loading(page: ft.Page, label: str = "Загрузка…") -> LoadingOverlay:
    overlay = LoadingOverlay(label)
    page.overlay.append(overlay)
    page.update()
    return overlay


def hide_loading(page: ft.Page, overlay: LoadingOverlay) -> None:
    if overlay in page.overlay:
        page.overlay.remove(overlay)
    page.update()


def skeleton_screen() -> ft.Shimmer:
    """Inline placeholder for repeat loads (period/date/tab switches)."""
    return ft.Shimmer(
        base_color=COLORS["bg_tertiary"],
        highlight_color=COLORS["bg_elevated"],
        expand=True,
        content=ft.ListView(
            expand=True,
            padding=16,
            spacing=12,
            controls=[
                ft.Container(height=44, width=220, border_radius=12, bgcolor=COLORS["bg_tertiary"]),
                *[ft.Container(height=140, border_radius=16, bgcolor=COLORS["bg_tertiary"]) for _ in range(3)],
            ],
        ),
    )


def error_state(message: str, on_retry: Callable[[], None]) -> ft.Container:
    return ft.Container(
        padding=32,
        alignment=ft.Alignment.CENTER,
        content=ft.Column(
            [
                ft.Icon(ft.Icons.CLOUD_OFF_OUTLINED, size=40, color=ERROR),
                ft.Text(message, color=TEXT_SECONDARY, text_align=ft.TextAlign.CENTER),
                SecondaryButton("Повторить", icon=ft.Icons.REFRESH, on_click=lambda _: on_retry()),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=14,
            tight=True,
        ),
    )
