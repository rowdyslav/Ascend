"""Run a screen's async build on the event loop.

Builds controls via `build_fn` (aiohttp fetches + control construction) while
showing a loading overlay so the UI stays responsive.
"""

from collections.abc import Awaitable, Callable
from typing import Protocol

import flet as ft

from app.components.loading import hide_loading, show_loading
from app.theme import ERROR
from app.utils.logger import logger


class ControlsContainer(Protocol):
    controls: list[ft.Control]


def load_screen(
    page: ft.Page,
    build_fn: Callable[[], Awaitable[list[ft.Control]]],
    root: ControlsContainer,
) -> None:
    """Build controls via `build_fn` in an async task and attach them to `root`.

    `root` must be a control exposing a mutable `.controls` list (Column,
    ListView, Row, ...). Any exception is surfaced as a friendly error text so a
    malformed API response can never crash the session.
    """
    overlay = show_loading(page, "Загрузка...")

    async def _load() -> None:
        try:
            try:
                controls = await build_fn()
            except Exception as exc:
                logger.exception("Screen load failed: %s", exc)
                controls = [ft.Text(f"Ошибка загрузки: {exc}", color=ERROR)]
            root.controls.clear()
            root.controls.extend(controls)
        finally:
            hide_loading(page, overlay)
            page.update()

    page.run_task(_load)
