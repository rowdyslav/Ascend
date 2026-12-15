import asyncio
from collections.abc import Callable
from datetime import date, timedelta

import flet as ft

from app.api_client import ApiClient, ApiError
from app.api_types import LabTest, MarkerHistoryEntry
from app.components.buttons import IconButton, PrimaryButton, SecondaryButton, submit_task
from app.components.card import AppCard, section_title
from app.components.charts import bar_chart, line_chart, pie_chart
from app.components.chips import Chip
from app.components.inputs import AppTextField, pick_date
from app.components.scaffold import MetricCard
from app.components.sheets import show_bottom_sheet
from app.theme import ACCENT, COLORS, ERROR, MUTED, SUCCESS, TEXT_SECONDARY, WARNING
from app.utils.async_loader import load_screen
from app.utils.constants import MONTHS_RU
from app.utils.feedback import show_snack

TABS = ["Календарь", "Вес", "Питание", "Протокол", "Анализы"]
PERIODS = [(7, "7 дней"), (30, "30 дней"), (90, "90 дней")]
LEGEND = [
    (SUCCESS, "закрыт 100%"),
    (WARNING, "частично"),
    (ERROR, "пропуски"),
    (COLORS["cal_lab"], "анализы"),
    (MUTED, "пусто"),
]


def _trend_from_history(history: list[MarkerHistoryEntry]) -> str:
    if len(history) < 2:
        return "flat"
    latest, previous = history[-1].value, history[-2].value
    if latest > previous:
        return "up"
    if latest < previous:
        return "down"
    return "flat"


def analytics_screen(page: ft.Page, api: ApiClient, navigate: Callable[[int], None]) -> ft.Control:
    active = 0
    today = date.today()
    calendar_month = today.replace(day=1)
    weight_period = 90
    nutrition_period = 30
    protocol_period = 30
    root = ft.Column(expand=True)

    def summary_row(*metrics: ft.Control | None) -> ft.Row:
        visible: list[ft.Control] = [metric for metric in metrics if metric is not None]
        return ft.Row(visible, scroll=ft.ScrollMode.AUTO, spacing=12)

    async def build() -> list[ft.Control]:
        tab_bar = ft.Row([], scroll=ft.ScrollMode.AUTO, spacing=8)
        for index, name in enumerate(TABS):
            selected = index == active
            tab_bar.controls.append(
                ft.Container(
                    content=Chip(
                        name,
                        color=ACCENT if selected else TEXT_SECONDARY,
                        bg=(ACCENT + "26") if selected else COLORS["bg_tertiary"],
                    ),
                    padding=ft.Padding.symmetric(horizontal=2, vertical=6),
                    on_click=lambda _, value=index: choose(value),
                    ink=True,
                )
            )
        content = ft.ListView(expand=True, spacing=12, padding=16)
        if active == 0:
            await calendar_view(content)
        elif active == 1:
            await weight_view(content)
        elif active == 2:
            await nutrition_view(content)
        elif active == 3:
            await protocol_view(content)
        else:
            await lab_view(content)
        return [ft.Container(content=tab_bar, padding=ft.Padding.only(left=16, right=16, top=12)), content]

    def choose(index: int) -> None:
        nonlocal active
        if index != active:
            active = index
            load_screen(page, build, root, full_screen=False)

    def period_selector(current: int, on_pick: Callable[[int], None]) -> ft.SegmentedButton:
        def on_change(event: ft.Event[ft.SegmentedButton]) -> None:
            if event.control.selected:
                on_pick(int(event.control.selected[0]))

        return ft.SegmentedButton(
            selected=[str(current)],
            segments=[ft.Segment(value=str(days), label=ft.Text(text)) for days, text in PERIODS],
            on_change=on_change,
            show_selected_icon=False,
        )

    async def calendar_view(content: ft.ListView) -> None:
        month = calendar_month.strftime("%Y-%m")
        days = {item.date: item for item in await api.get_calendar(month)}
        first = calendar_month
        next_month = date(first.year + (first.month == 12), 1 if first.month == 12 else first.month + 1, 1)
        month_len = (next_month - first).days

        def cell(day_number: int | None) -> ft.Control:
            if day_number is None:
                return ft.Container(expand=True, aspect_ratio=1)
            current = date(first.year, first.month, day_number).isoformat()
            item = days.get(current)
            color = item.color if item else MUTED
            return ft.Container(
                expand=True,
                aspect_ratio=1,
                content=ft.Text(str(day_number), size=13, text_align=ft.TextAlign.CENTER),
                alignment=ft.Alignment.CENTER,
                bgcolor=color + "66",
                border=ft.Border.all(1, color),
                border_radius=10,
                on_click=lambda _, value=current: page.run_task(day_summary, value),
                ink=True,
            )

        slots = [None] * first.weekday() + list(range(1, month_len + 1))
        slots.extend([None] * (-len(slots) % 7))
        weeks: list[ft.Control] = [
            ft.Row([cell(number) for number in slots[offset : offset + 7]], spacing=4)
            for offset in range(0, len(slots), 7)
        ]

        def shift(step: int) -> None:
            nonlocal calendar_month
            index = calendar_month.year * 12 + (calendar_month.month - 1) + step
            calendar_month = date(index // 12, index % 12 + 1, 1)
            load_screen(page, build, root, full_screen=False)

        content.controls.extend(
            [
                section_title(
                    f"{MONTHS_RU[first.month - 1]} {first.year}",
                    ft.Row(
                        [
                            IconButton(ft.Icons.CHEVRON_LEFT, size=38, on_click=lambda _: shift(-1)),
                            IconButton(ft.Icons.CHEVRON_RIGHT, size=38, on_click=lambda _: shift(1)),
                        ],
                        tight=True,
                        spacing=0,
                    ),
                ),
                ft.Row(
                    [
                        ft.Container(
                            expand=True,
                            content=ft.Text(name, text_align=ft.TextAlign.CENTER, color=TEXT_SECONDARY, size=11),
                        )
                        for name in ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
                    ],
                    spacing=4,
                ),
                ft.Column(weeks, spacing=4),
                AppCard(
                    ft.Row(
                        [
                            ft.Row(
                                [
                                    ft.Container(width=8, height=8, border_radius=4, bgcolor=color),
                                    ft.Text(text, size=12, color=TEXT_SECONDARY),
                                ],
                                spacing=5,
                                tight=True,
                            )
                            for color, text in LEGEND
                        ],
                        wrap=True,
                        spacing=10,
                        run_spacing=6,
                    )
                ),
            ]
        )

    async def day_summary(day_value: str) -> None:
        try:
            item = await api.get_day(day_value)
        except ApiError as exc:
            show_snack(page, str(exc), error=True)
            return
        day = item.day
        uncompleted = item.uncompleted
        missing = list(uncompleted.protocol)
        if uncompleted.workout:
            missing.append("Тренировка")
        if uncompleted.nutrition:
            missing.append("Питание")
        if uncompleted.metrics:
            missing.append("Метрики")
        rows: list[ft.Control] = [
            ft.Row(
                [
                    ft.Icon(ft.Icons.INFO_OUTLINE, size=16, color=ACCENT),
                    ft.Text(f"Выполнение: {day.completion_pct}%", expand=True),
                ],
                spacing=8,
            ),
            ft.Row(
                [
                    ft.Icon(ft.Icons.RESTAURANT, size=16, color=TEXT_SECONDARY),
                    ft.Text(f"Приёмов пищи: {item.meal_count}", expand=True),
                ],
                spacing=8,
            ),
            ft.Row(
                [
                    ft.Icon(ft.Icons.FITNESS_CENTER, size=16, color=TEXT_SECONDARY),
                    ft.Text(f"Тренировок: {len(item.workouts)}", expand=True),
                ],
                spacing=8,
            ),
            ft.Row(
                [
                    ft.Icon(ft.Icons.MEDICATION, size=16, color=TEXT_SECONDARY),
                    ft.Text("Протокол: " + (", ".join(uncompleted.protocol) or "выполнен"), expand=True),
                ],
                spacing=8,
            ),
        ]
        if missing:
            rows.append(ft.Text("Незавершено: " + ", ".join(missing), size=12, color=WARNING))
        sheet_controls: list[ft.Control] = [
            ft.Text(day_value, size=20, weight=ft.FontWeight.BOLD),
            AppCard(ft.Column(rows, spacing=10, tight=True), padding=12),
            SecondaryButton("Закрыть", icon=ft.Icons.CLOSE, on_click=lambda _: page.pop_dialog(), expand=True),
        ]
        show_bottom_sheet(page, ft.Column(sheet_controls, tight=True, spacing=10))

    async def weight_view(content: ft.ListView) -> None:
        end = today
        start = end - timedelta(days=weight_period - 1)
        data = await api.get_weight_analytics(start.isoformat(), end.isoformat())
        points = data.points
        content.controls.append(
            section_title(
                "Вес",
                period_selector(
                    weight_period,
                    lambda days: _set_period("weight", days),
                ),
            )
        )
        if points:
            last = points[-1].weight_kg
            content.controls.append(
                summary_row(
                    MetricCard(
                        "Вес сегодня",
                        f"{last:.1f}",
                        "кг",
                        delta=f"{data.delta:+.1f} кг",
                        icon=ft.Icons.MONITOR_WEIGHT,
                        color=ACCENT,
                    )
                )
            )
            ma7_by_date = {item.date: item.value for item in data.ma7}
            ma30_by_date = {item.date: item.value for item in data.ma30}
            content.controls.append(
                AppCard(
                    line_chart(
                        {
                            "Вес": [item.weight_kg for item in points],
                            "MA7": [ma7_by_date.get(item.date) for item in points],
                            "MA30": [ma30_by_date.get(item.date) for item in points],
                        },
                        [item.date[5:] for item in points],
                        unit=" кг",
                    )
                )
            )
        else:
            content.controls.append(
                AppCard(
                    ft.Column(
                        [
                            ft.Text("Нет измерений веса за период", weight=ft.FontWeight.W_600),
                            ft.Text(
                                "Добавьте измерения веса на экране «Сегодня» или выберите больший период.",
                                size=12,
                                color=TEXT_SECONDARY,
                            ),
                        ],
                        spacing=6,
                        tight=True,
                    )
                )
            )

    def _set_period(target: str, days: int) -> None:
        nonlocal weight_period, nutrition_period, protocol_period
        if target == "weight":
            weight_period = days
        elif target == "nutrition":
            nutrition_period = days
        else:
            protocol_period = days
        load_screen(page, build, root, full_screen=False)

    async def nutrition_view(content: ft.ListView) -> None:
        end = today
        start = end - timedelta(days=nutrition_period - 1)
        data = await api.get_nutrition_analytics(start.isoformat(), end.isoformat())
        averages = data.averages
        macros = [
            ft.Row(
                [ft.Text("Белки", size=13, expand=True), ft.Text(f"{averages.protein_g:.0f} г", color=TEXT_SECONDARY)]
            ),
            ft.Row([ft.Text("Жиры", size=13, expand=True), ft.Text(f"{averages.fat_g:.0f} г", color=TEXT_SECONDARY)]),
            ft.Row(
                [ft.Text("Углеводы", size=13, expand=True), ft.Text(f"{averages.carbs_g:.0f} г", color=TEXT_SECONDARY)]
            ),
        ]
        content.controls.extend(
            [
                section_title(
                    "Питание", period_selector(nutrition_period, lambda days: _set_period("nutrition", days))
                ),
                summary_row(
                    MetricCard(
                        "Ккал в среднем",
                        f"{averages.kcal:.0f}",
                        "ккал",
                        icon=ft.Icons.LOCAL_FIRE_DEPARTMENT,
                        color=ACCENT,
                        width=160,
                    )
                ),
                AppCard(
                    ft.Column(
                        [
                            ft.Text("Калории по дням", weight=ft.FontWeight.W_600),
                            bar_chart(
                                {"Ккал": [row.kcal for row in data.daily]},
                                [row.date[5:] for row in data.daily],
                                height=170,
                            ),
                        ],
                        spacing=8,
                        tight=True,
                    )
                )
                if data.daily
                else AppCard(ft.Text("Нет записей питания за период", color=TEXT_SECONDARY)),
                AppCard(
                    ft.Column(
                        [
                            ft.Text("Макроэлементы в среднем", weight=ft.FontWeight.W_600),
                            *macros,
                        ],
                        spacing=8,
                        tight=True,
                    )
                ),
                AppCard(
                    ft.Column(
                        [
                            ft.Text("Распределение макроэлементов (ккал)", weight=ft.FontWeight.W_600),
                            pie_chart(
                                {
                                    "Белки": averages.protein_g * 4,
                                    "Жиры": averages.fat_g * 9,
                                    "Углеводы": averages.carbs_g * 4,
                                }
                            ),
                        ],
                        spacing=10,
                        tight=True,
                    )
                ),
                AppCard(
                    ft.Column(
                        [
                            ft.Text("Дни выше лимита калорий", weight=ft.FontWeight.W_600),
                            ft.Row(
                                [Chip(value[5:], WARNING, WARNING + "22") for value in data.over_calorie_days]
                                or [ft.Text("Нет дней выше лимита", size=12, color=SUCCESS)],
                                wrap=True,
                                spacing=6,
                                run_spacing=6,
                            ),
                        ],
                        spacing=8,
                        tight=True,
                    )
                ),
            ]
        )

    async def protocol_view(content: ft.ListView) -> None:
        end = today
        start = end - timedelta(days=protocol_period - 1)
        data = await api.get_protocol_analytics(start.isoformat(), end.isoformat())
        content.controls.append(
            section_title("Протокол", period_selector(protocol_period, lambda days: _set_period("protocol", days)))
        )
        content.controls.append(
            summary_row(
                MetricCard(
                    "Выполнение за период",
                    f"{data.completion_pct:.0f}",
                    "%",
                    icon=ft.Icons.CHECK_CIRCLE,
                    color=ACCENT,
                    width=184,
                )
            )
        )
        content.controls.append(
            AppCard(
                ft.Column(
                    [
                        ft.Text("Прогресс за период", weight=ft.FontWeight.W_600),
                        ft.ProgressBar(value=data.completion_pct / 100, color=ACCENT),
                    ],
                    spacing=10,
                    tight=True,
                )
            )
        )
        content.controls.append(
            AppCard(
                ft.Column(
                    [
                        ft.Text("Чаще всего пропущены", weight=ft.FontWeight.W_600),
                        *(
                            [
                                ft.Row(
                                    [
                                        ft.Text(row.item, expand=True),
                                        Chip(f"{row.missed} проп.", WARNING, WARNING + "22"),
                                    ],
                                    spacing=8,
                                )
                                for row in data.top_missed
                            ]
                            or [ft.Text("Нет пропусков за период", color=SUCCESS, size=13)]
                        ),
                    ],
                    spacing=8,
                    tight=True,
                )
            )
        )
        content.controls.append(
            AppCard(
                ft.Column(
                    [
                        ft.Text("Остатки", weight=ft.FontWeight.W_600),
                        *(
                            [
                                ft.Row(
                                    [
                                        ft.Icon(ft.Icons.WARNING_AMBER, size=16, color=WARNING),
                                        ft.Text(row.name, expand=True),
                                        ft.Text(f"{row.stock_remaining:g}", color=WARNING),
                                    ],
                                    spacing=6,
                                )
                                for row in data.stock_warnings
                            ]
                            or [ft.Text("Предупреждений по остаткам нет", color=TEXT_SECONDARY, size=13)]
                        ),
                    ],
                    spacing=8,
                    tight=True,
                )
            )
        )

    async def lab_view(content: ft.ListView) -> None:
        tests = await api.list_lab_tests()
        content.controls.append(
            section_title("Анализы", ft.TextButton("Добавить", icon=ft.Icons.ADD, on_click=lambda _: add_lab()))
        )
        if not tests:
            content.controls.append(
                AppCard(
                    ft.Column(
                        [
                            ft.Icon(ft.Icons.BIOTECH_OUTLINED, size=36, color=ACCENT),
                            ft.Text("Анализов пока нет", size=16, weight=ft.FontWeight.W_600),
                            ft.Text(
                                "Добавьте первый анализ, чтобы отслеживать маркеры и их динамику.",
                                size=12,
                                color=TEXT_SECONDARY,
                            ),
                            PrimaryButton("Добавить анализ", icon=ft.Icons.ADD, on_click=lambda _: add_lab()),
                        ],
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=10,
                        tight=True,
                    )
                )
            )
            return

        names = list(dict.fromkeys(marker.name for test in tests for marker in test.markers))
        histories = await asyncio.gather(*(api.get_marker_history(name) for name in names), return_exceptions=True)
        trends = {
            name: (_trend_from_history(result) if isinstance(result, list) else "flat")
            for name, result in zip(names, histories, strict=True)
        }

        for test in tests:
            markers = test.markers
            rows: list[ft.Control] = []
            for marker in markers:
                trend = trends.get(marker.name, "flat")
                icon = (
                    ft.Icons.ARROW_UPWARD
                    if trend == "up"
                    else ft.Icons.ARROW_DOWNWARD
                    if trend == "down"
                    else ft.Icons.REMOVE
                )
                color = ERROR if marker.flag in {"high", "low"} else SUCCESS
                flag_label = {"high": "выше нормы", "low": "ниже нормы"}.get(marker.flag or "", "")
                rows.append(
                    ft.Row(
                        [
                            ft.Column(
                                [
                                    ft.Text(marker.name, weight=ft.FontWeight.W_500),
                                    *([ft.Text(flag_label, size=11, color=color)] if flag_label else []),
                                ],
                                expand=True,
                                spacing=2,
                            ),
                            ft.Text(f"{marker.value:g} {marker.unit}"),
                            ft.Icon(
                                icon,
                                color=color,
                                tooltip="Динамика к прошлому анализу" if trend != "flat" else "Без изменений",
                            ),
                        ]
                    )
                )
            rows.append(
                ft.TextButton("Добавить маркер", icon=ft.Icons.ADD, on_click=lambda _, value=test: add_marker(value))
            )
            content.controls.append(
                AppCard(
                    ft.Column(
                        [
                            ft.Text(f"{test.date} · {test.panel_name or 'Панель'}", weight=ft.FontWeight.W_600),
                            *([ft.Text(test.lab, size=12, color=TEXT_SECONDARY)] if test.lab else []),
                            *(
                                rows
                                if markers
                                else [ft.Text("Маркеры ещё не добавлены", size=13, color=TEXT_SECONDARY), rows[0]]
                            ),
                        ],
                        spacing=8,
                        tight=True,
                    )
                )
            )

    def add_lab() -> None:
        panel = AppTextField("Название панели")
        laboratory = AppTextField("Лаборатория")
        test_date = today
        date_field = AppTextField("Дата анализа", value=test_date.isoformat())
        date_field.read_only = True

        def on_date(picked: date) -> None:
            nonlocal test_date
            test_date = picked
            date_field.value = picked.isoformat()
            date_field.update()

        async def save() -> None:
            try:
                await api.create_lab_test(
                    {
                        "date": test_date.isoformat(),
                        "panel_name": panel.value or None,
                        "lab": laboratory.value or None,
                    }
                )
                page.pop_dialog()
                show_snack(page, "Анализ создан")
                load_screen(page, build, root, full_screen=False)
            except ApiError as exc:
                show_snack(page, str(exc), error=True)

        save_button = PrimaryButton("Создать", on_click=lambda _: submit_task(page, save_button, save))
        dialog = ft.AlertDialog(
            title=ft.Text("Новый анализ"),
            content=ft.Column(
                [
                    ft.Row(
                        [
                            date_field,
                            IconButton(
                                ft.Icons.CALENDAR_MONTH, size=44, on_click=lambda _: pick_date(page, test_date, on_date)
                            ),
                        ]
                    ),
                    panel,
                    laboratory,
                ],
                tight=True,
            ),
            actions=[ft.TextButton("Отмена", on_click=lambda _: page.pop_dialog()), save_button],
        )
        page.show_dialog(dialog)

    def add_marker(test: LabTest) -> None:
        name = AppTextField("Маркер")
        value = AppTextField("Значение", keyboard_type=ft.KeyboardType.NUMBER)
        unit = AppTextField("Единица")
        category = AppTextField("Категория", hint="ОАК / биохимия / гормоны / ...")
        ref_min = AppTextField("Реф. минимум", keyboard_type=ft.KeyboardType.NUMBER)
        ref_max = AppTextField("Реф. максимум", keyboard_type=ft.KeyboardType.NUMBER)

        async def save() -> None:
            if not (name.value or "").strip() or not (unit.value or "").strip():
                show_snack(page, "Укажите название маркера и единицу", error=True)
                return
            try:
                marker_value = float((value.value or "").replace(",", "."))
                min_value = float(ref_min.value) if ref_min.value else None
                max_value = float(ref_max.value) if ref_max.value else None
            except ValueError:
                show_snack(page, "Значение и референсы должны быть числами", error=True)
                return
            if min_value is not None and max_value is not None and min_value > max_value:
                show_snack(page, "Реф. минимум не может быть больше максимума", error=True)
                return
            try:
                await api.add_lab_marker(
                    test.id,
                    {
                        "category": category.value or "прочее",
                        "name": name.value.strip(),
                        "value": marker_value,
                        "unit": unit.value.strip(),
                        "ref_min": min_value,
                        "ref_max": max_value,
                    },
                )
                page.pop_dialog()
                show_snack(page, "Маркер добавлен")
                load_screen(page, build, root, full_screen=False)
            except ApiError as exc:
                show_snack(page, str(exc), error=True)

        save_button = PrimaryButton("Сохранить", on_click=lambda _: submit_task(page, save_button, save))
        dialog = ft.AlertDialog(
            title=ft.Text(f"Маркер · {test.panel_name or test.date}"),
            content=ft.Column([name, value, unit, category, ref_min, ref_max], tight=True, scroll=ft.ScrollMode.AUTO),
            actions=[ft.TextButton("Отмена", on_click=lambda _: page.pop_dialog()), save_button],
        )
        page.show_dialog(dialog)

    load_screen(page, build, root)
    return root
