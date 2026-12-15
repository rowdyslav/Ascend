"""Run a screen's async build on the event loop.

First load shows a full-screen overlay; repeat loads swap the container content
for an inline shimmer skeleton. Failures render a retryable error state.
"""

from collections.abc import Awaitable, Callable
from contextlib import suppress
from typing import Protocol

import flet as ft

from app.components.loading import error_state, hide_loading, show_loading, skeleton_screen
from app.utils.logger import logger


class ControlsContainer(Protocol):
    controls: list[ft.Control]


def load_screen(
    page: ft.Page,
    build_fn: Callable[[], Awaitable[list[ft.Control]]],
    root: ControlsContainer,
    *,
    full_screen: bool | None = None,
) -> None:
    """Build controls via `build_fn` in an async task and attach them to `root`."""
    use_overlay = (not root.controls) if full_screen is None else full_screen
    overlay = show_loading(page, "Загрузка...") if use_overlay else None
    if not use_overlay:
        root.controls[:] = [skeleton_screen()]
        with suppress(RuntimeError):
            page.update()

    async def _load() -> None:
        try:
            try:
                controls = await build_fn()
            except Exception as exc:
                logger.exception("Screen load failed: %s", exc)
                controls = [error_state(str(exc), lambda: load_screen(page, build_fn, root, full_screen=False))]
            root.controls.clear()
            root.controls.extend(controls)
        finally:
            if overlay is not None:
                hide_loading(page, overlay)
            with suppress(RuntimeError):
                page.update()

    page.run_task(_load)
