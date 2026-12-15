from collections.abc import Callable
from datetime import date

import flet as ft

from app.theme import ACCENT, MUTED, SUCCESS, TEXT, TEXT_SECONDARY, WARNING

ZONES = [
    "дельта Л",
    "дельта П",
    "бицепс Л",
    "бицепс П",
    "квад Л",
    "квад П",
    "ягодица Л",
    "ягодица П",
    "живот",
    "бедро Л",
    "бедро П",
    "живот низ",
]


class BodyMap(ft.Column):
    """Grid of injection zones coloured by how long ago each one was used."""

    def __init__(
        self, last_use: dict[str, str | None], on_zone: Callable[[str], None], highlight: str | None = None
    ) -> None:
        tiles: list[ft.Control] = []
        for zone in ZONES:
            last = last_use.get(zone)
            if not last:
                color, subtitle = MUTED, "не было"
            else:
                age = (date.today() - date.fromisoformat(last)).days
                color = SUCCESS if age < 7 else WARNING
                subtitle = f"{last[5:]} · {age} дн."
            suggested = zone == highlight
            if suggested:
                subtitle = "Рекомендована" if not last else f"Рекомендована · {subtitle}"
            tiles.append(
                ft.Container(
                    content=ft.Column(
                        [
                            ft.Text(
                                zone,
                                size=12,
                                weight=ft.FontWeight.W_600 if suggested else ft.FontWeight.NORMAL,
                                text_align=ft.TextAlign.CENTER,
                                color=TEXT,
                            ),
                            ft.Text(
                                subtitle,
                                size=10,
                                text_align=ft.TextAlign.CENTER,
                                color=ACCENT if suggested else TEXT_SECONDARY,
                            ),
                        ],
                        tight=True,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    bgcolor=(ACCENT + "26") if suggested else color + "33",
                    border=ft.Border.all(2 if suggested else 1, ACCENT if suggested else color),
                    border_radius=12,
                    padding=10,
                    width=112,
                    on_click=lambda e, name=zone: on_zone(name),
                    ink=True,
                )
            )
        super().__init__(
            [
                ft.Text("Карта зон", size=17, weight=ft.FontWeight.W_600),
                ft.Row(tiles[:2], alignment=ft.MainAxisAlignment.CENTER),
                ft.Row(tiles[2:4], alignment=ft.MainAxisAlignment.CENTER),
                ft.Row(tiles[4:6], alignment=ft.MainAxisAlignment.CENTER),
                ft.Row(tiles[6:8], alignment=ft.MainAxisAlignment.CENTER),
                ft.Row(tiles[8:10], alignment=ft.MainAxisAlignment.CENTER),
                ft.Row(tiles[10:], alignment=ft.MainAxisAlignment.CENTER),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=8,
        )
