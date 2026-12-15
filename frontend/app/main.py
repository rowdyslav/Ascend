import flet as ft

from app.api_client import ApiClient
from app.components.bottom_nav import bottom_nav
from app.screens.analytics import analytics_screen
from app.screens.nutrition import nutrition_screen
from app.screens.protocol import protocol_screen
from app.screens.today import today_screen
from app.screens.workouts import workouts_screen
from app.theme import apply_theme

SCREENS = [today_screen, workouts_screen, nutrition_screen, protocol_screen, analytics_screen]


def main(page: ft.Page) -> None:
    apply_theme(page)
    if not page.web:
        page.window.width = 420
        page.window.height = 860
    api = ApiClient()
    page.on_close = lambda _: page.run_task(api.close)
    index = 0

    body = ft.Container(expand=True)
    nav_slot = ft.Container()

    def navigate(target: int) -> None:
        nonlocal index
        index = target
        body.content = SCREENS[target](page, api, navigate)
        nav_slot.content = bottom_nav(target, navigate)
        page.update()

    nav_slot.content = bottom_nav(index, navigate)
    body.content = SCREENS[0](page, api, navigate)
    page.add(ft.Column([body, nav_slot], expand=True, spacing=0))


if __name__ == "__main__":
    ft.run(main)
