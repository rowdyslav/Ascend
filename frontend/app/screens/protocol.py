from collections.abc import Callable
from datetime import date

import flet as ft

from app.api_client import ApiClient, ApiError
from app.api_types import JsonValue, ProtocolItem, ProtocolSchedule
from app.components.body_map import BodyMap
from app.components.card import AppCard, section_title
from app.components.chips import Chip
from app.theme import ACCENT, SUCCESS, TEXT_SECONDARY, TEXT_TERTIARY, WARNING
from app.utils.async_loader import load_screen
from app.utils.constants import STOCK_WARNING_THRESHOLD
from app.utils.feedback import show_snack


def protocol_screen(page: ft.Page, api: ApiClient, navigate: Callable[[int], None]) -> ft.Control:
    root = ft.Column(expand=True)

    def draw() -> None:
        async def build() -> list[ft.Control]:
            today = date.today()
            try:
                items = await api.list_protocol_items()
                schedule: dict[str, ProtocolSchedule] = {
                    item.id: await api.get_protocol_schedule(item.id, today.isoformat()) for item in items
                }
                rotation = await api.get_injection_rotation()
            except ApiError as exc:
                return [ft.Text(str(exc))]
            view = ft.ListView(expand=True, spacing=12, padding=16)
            view.controls.append(
                section_title(
                    "Протокол",
                    ft.IconButton(ft.Icons.ADD, icon_color=ACCENT, tooltip="Создать", on_click=lambda _: edit_item()),
                )
            )
            grouped: dict[str, list[ProtocolItem]] = {"Утро": [], "С едой": [], "Вечер": [], "На ночь": []}
            for item in items:
                times = item.schedule_times
                hour = int(times[0].split(":")[0]) if times else 12
                title = "Утро" if hour < 11 else "С едой" if hour < 17 else "Вечер" if hour < 21 else "На ночь"
                grouped[title].append(item)
            for title, group in grouped.items():
                if not group:
                    continue
                rows: list[ft.Control] = []
                for item in group:
                    logs = schedule[item.id].logs
                    taken = any(log.status == "taken" for log in logs)
                    time_text = ", ".join(value[:5] for value in item.schedule_times) or "по расписанию"
                    rows.append(
                        ft.Container(
                            content=ft.Row(
                                [
                                    ft.Column(
                                        [
                                            ft.Text(item.name, weight=ft.FontWeight.W_600),
                                            ft.Text(
                                                f"{time_text} · {item.planned_dose_value} {item.planned_dose_unit} · {item.route or '—'}",
                                                size=12,
                                                color=TEXT_SECONDARY,
                                            ),
                                        ],
                                        expand=True,
                                    ),
                                    Chip(
                                        "Принято" if taken else "Ожидается",
                                        SUCCESS if taken else WARNING,
                                        (SUCCESS + "33") if taken else (WARNING + "22"),
                                    ),
                                    ft.IconButton(
                                        ft.Icons.DONE, icon_color=ACCENT, on_click=lambda _, entry=item: log_form(entry)
                                    ),
                                ],
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                            on_click=lambda e, entry=item: detail(entry),
                            ink=True,
                        )
                    )
                view.controls.append(ft.Text(title.upper(), size=11, weight=ft.FontWeight.W_600, color=TEXT_TERTIARY))
                view.controls.append(AppCard(ft.Column(rows, spacing=10, tight=True)))

            def select_zone(zone: str) -> None:
                async def open_sheet() -> None:
                    try:
                        logs = await api.get_site_history(zone)
                    except ApiError as exc:
                        show_snack(page, str(exc), error=True)
                        return
                    rows: list[ft.Control] = [
                        ft.Text(f"{log.date} {log.time[:5]} · {log.actual_dose_value} {log.actual_dose_unit}")
                        for log in logs
                    ] or [ft.Text("Нет записей")]
                    dialog = ft.AlertDialog(
                        title=ft.Text(zone),
                        content=ft.Column(rows, tight=True, scroll=ft.ScrollMode.AUTO),
                        actions=[
                            ft.TextButton("Закрыть", on_click=lambda _: page.pop_dialog()),
                            ft.FilledButton(
                                "Добавить инъекцию",
                                icon=ft.Icons.ADD,
                                on_click=lambda _, z=zone: page.run_task(add_injection, z),
                            ),
                        ],
                    )
                    page.show_dialog(dialog)

                async def add_injection(zone: str) -> None:
                    injection = next((item for item in items if item.category == "injection"), None)
                    if injection is None:
                        show_snack(page, "Нет инъекционных препаратов", error=True)
                        return
                    page.pop_dialog()
                    side = "left" if zone.endswith(" Л") else "right" if zone.endswith(" П") else None
                    log_form(
                        injection, preset_site=zone, preset_side=side, after_save=lambda: page.run_task(open_sheet)
                    )

                page.run_task(open_sheet)

            view.controls.append(
                AppCard(
                    ft.Column(
                        [
                            section_title(
                                "Инъекции",
                                ft.FilledButton(
                                    "Авто-ротация",
                                    icon=ft.Icons.AUTORENEW,
                                    on_click=lambda _: show_snack(page, "Предложенная зона: " + rotation.suggestion),
                                ),
                            ),
                            BodyMap(rotation.zones, select_zone),
                            ft.Text(
                                "Зелёный — использована недавно (< 7 дней); жёлтый — давно; серый — ещё не было. Нажмите на зону для истории.",
                                size=12,
                                color=TEXT_SECONDARY,
                            ),
                        ],
                        spacing=10,
                        tight=True,
                    )
                )
            )
            return [view]

        load_screen(page, build, root)

    def log_form(
        item: ProtocolItem,
        preset_site: str | None = None,
        preset_side: str | None = None,
        after_save: Callable[[], object] | None = None,
    ) -> None:
        actual = ft.TextField(
            label="Фактическая доза", value=str(item.planned_dose_value), keyboard_type=ft.KeyboardType.NUMBER
        )
        unit = ft.Dropdown(
            label="Единица",
            value=item.planned_dose_unit,
            options=[
                ft.dropdown.Option(item.planned_dose_unit),
                ft.dropdown.Option("mg"),
                ft.dropdown.Option("ml"),
                ft.dropdown.Option("mcg"),
                ft.dropdown.Option("IU"),
                ft.dropdown.Option("capsule"),
            ],
        )
        moment = ft.TextField(label="Время (HH:MM)", value=date.today().strftime("%H:%M"))
        site = ft.Dropdown(
            label="Зона",
            value=preset_site if preset_site is not None else item.default_site,
            options=[
                ft.dropdown.Option(name)
                for name in [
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
            ],
            visible=item.category == "injection",
        )
        side = ft.Dropdown(
            label="Сторона",
            value=preset_side,
            options=[ft.dropdown.Option("left", "Левая"), ft.dropdown.Option("right", "Правая")],
            visible=item.category == "injection",
        )
        reaction = ft.TextField(label="Реакция", visible=item.category == "injection")
        comment = ft.TextField(label="Комментарий", multiline=True)

        async def submit(force: bool = False) -> None:
            try:
                await api.log_dose(
                    item.id,
                    {
                        "actual_dose_value": float(actual.value or ""),
                        "actual_dose_unit": unit.value,
                        "time": moment.value or "",
                        "site": site.value,
                        "side": side.value,
                        "reaction": reaction.value or None,
                        "comment": comment.value or None,
                        "force_duplicate": force,
                    },
                )
                page.pop_dialog()
                show_snack(page, "Приём сохранён")
                if after_save:
                    after_save()
                else:
                    draw()
            except (TypeError, ValueError, ApiError) as exc:
                if "Уже отмечено" in str(exc) and not force:
                    duplicate = ft.AlertDialog(
                        title=ft.Text("Повторный приём"),
                        content=ft.Text(f"{exc}. Повторить?"),
                        actions=[
                            ft.TextButton("Отмена", on_click=lambda _: page.pop_dialog()),
                            ft.FilledButton(
                                "Повторить",
                                on_click=lambda _: (page.pop_dialog(), page.run_task(submit, True)),
                            ),
                        ],
                    )
                    page.show_dialog(duplicate)
                else:
                    show_snack(page, str(exc), True)

        dialog = ft.AlertDialog(
            title=ft.Text(item.name),
            content=ft.Column(
                [actual, unit, moment, site, side, reaction, comment], tight=True, scroll=ft.ScrollMode.AUTO
            ),
            actions=[
                ft.TextButton("Отмена", on_click=lambda _: page.pop_dialog()),
                ft.FilledButton("Подтвердить", on_click=lambda _: page.run_task(submit)),
            ],
        )
        page.show_dialog(dialog)

    def detail(item: ProtocolItem) -> None:
        async def load_history() -> None:
            try:
                history = await api.get_protocol_item_history(item.id)
            except ApiError:
                history = []
            stock = item.stock_remaining
            progress = min((stock or 0) / 30, 1) if stock is not None else 0
            dialog = ft.AlertDialog(
                title=ft.Text(item.name),
                content=ft.Column(
                    [
                        ft.Text(f"План: {item.planned_dose_value} {item.planned_dose_unit}"),
                        ft.Text(f"Остаток: {stock if stock is not None else 'не ведётся'}"),
                        ft.ProgressBar(
                            value=progress,
                            color=WARNING if stock is not None and stock <= STOCK_WARNING_THRESHOLD else ACCENT,
                        ),
                        ft.Text("История", weight=ft.FontWeight.W_600),
                        *[
                            ft.Text(
                                f"{entry.date} {entry.time[:5]} · {entry.actual_dose_value} {entry.actual_dose_unit}",
                                size=12,
                            )
                            for entry in history[:8]
                        ],
                    ],
                    tight=True,
                    scroll=ft.ScrollMode.AUTO,
                ),
                actions=[
                    ft.TextButton("Редактировать", on_click=lambda _: (page.pop_dialog(), edit_item(item))),
                    ft.TextButton("Закрыть", on_click=lambda _: page.pop_dialog()),
                ],
            )
            page.show_dialog(dialog)

        page.run_task(load_history)

    def edit_item(existing: ProtocolItem | None = None) -> None:
        name = ft.TextField(label="Название", value=existing.name if existing else "")
        category = ft.Dropdown(
            label="Категория",
            value=existing.category if existing else "supplement",
            options=[ft.dropdown.Option(value) for value in ["supplement", "drug", "topical", "injection"]],
        )
        dose = ft.TextField(
            label="Доза",
            value=str(existing.planned_dose_value) if existing else "",
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        unit = ft.Dropdown(
            label="Единица",
            value=existing.planned_dose_unit if existing else "mg",
            options=[ft.dropdown.Option(value) for value in ["mg", "ml", "mcg", "IU", "capsule", "portion"]],
        )
        times = ft.TextField(
            label="Время через запятую",
            value=", ".join(existing.schedule_times) if existing else "",
            hint_text="08:00, 20:00",
        )
        weekdays = ft.TextField(
            label="Дни недели 1–7",
            value=", ".join(str(x) for x in existing.weekdays) if existing else "",
            hint_text="пусто = ежедневно",
        )
        route = ft.Dropdown(
            label="Путь",
            value=existing.route if existing else None,
            options=[ft.dropdown.Option(value) for value in ["oral", "im", "sc", "topical"]],
        )
        start_date = ft.TextField(
            label="Начало (ГГГГ-ММ-ДД)", value=existing.start_date if existing else date.today().isoformat()
        )
        end_date = ft.TextField(label="Конец (пусто = бессрочно)", value=(existing.end_date or "") if existing else "")
        default_site = ft.Dropdown(
            label="Зона по умолчанию",
            value=existing.default_site if existing else None,
            options=[
                ft.dropdown.Option(zone)
                for zone in [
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
            ],
            visible=bool(existing and existing.category == "injection"),
        )
        stock = ft.TextField(
            label="Остаток",
            value=str(existing.stock_remaining or "") if existing else "",
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        required = ft.Checkbox(label="Обязательный", value=existing.is_required if existing else True)

        def on_category(_: ft.Event[ft.Dropdown]) -> None:
            default_site.visible = category.value == "injection"
            default_site.update()

        category.on_select = on_category

        async def save(_: ft.Event[ft.Button]) -> None:
            try:
                payload: dict[str, JsonValue] = {
                    "name": name.value,
                    "category": category.value,
                    "planned_dose_value": float(dose.value or ""),
                    "planned_dose_unit": unit.value,
                    "schedule_times": [
                        part.strip() + (":00" if len(part.strip()) == 5 else "")
                        for part in (times.value or "").split(",")
                        if part.strip()
                    ],
                    "weekdays": [int(part) for part in (weekdays.value or "").split(",") if part.strip()],
                    "route": route.value,
                    "default_site": default_site.value if category.value == "injection" else None,
                    "start_date": date.fromisoformat(start_date.value or "").isoformat(),
                    "end_date": date.fromisoformat(end_date.value).isoformat() if end_date.value else None,
                    "stock_remaining": float(stock.value) if stock.value else None,
                    "is_required": bool(required.value),
                }
                if existing:
                    await api.update_protocol_item(existing.id, payload)
                else:
                    await api.create_protocol_item(payload)
                page.pop_dialog()
                draw()
            except (TypeError, ValueError, ApiError) as exc:
                show_snack(page, str(exc), True)

        dialog = ft.AlertDialog(
            title=ft.Text("Препарат"),
            content=ft.Column(
                [
                    name,
                    category,
                    dose,
                    unit,
                    times,
                    weekdays,
                    route,
                    start_date,
                    end_date,
                    default_site,
                    stock,
                    required,
                ],
                tight=True,
                scroll=ft.ScrollMode.AUTO,
            ),
            actions=[
                ft.TextButton("Отмена", on_click=lambda _: page.pop_dialog()),
                ft.FilledButton("Сохранить", on_click=lambda e: page.run_task(save, e)),
            ],
        )
        page.show_dialog(dialog)

    draw()
    return root
