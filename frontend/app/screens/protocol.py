import asyncio
from collections.abc import Callable
from datetime import UTC, date, datetime, time

import flet as ft

from app.api_client import ApiClient, ApiError
from app.api_types import JsonValue, ProtocolItem, ProtocolSchedule
from app.components.body_map import ZONES, BodyMap
from app.components.buttons import IconButton, PrimaryButton, SecondaryButton, submit_task
from app.components.card import AppCard, section_title
from app.components.chips import Chip
from app.components.inputs import AppTextField, pick_date, pick_time
from app.theme import ACCENT, SUCCESS, TEXT_SECONDARY, TEXT_TERTIARY, WARNING
from app.utils.async_loader import load_screen
from app.utils.constants import STOCK_WARNING_THRESHOLD
from app.utils.feedback import show_snack

WEEKDAY_LABELS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]


def protocol_screen(page: ft.Page, api: ApiClient, navigate: Callable[[int], None]) -> ft.Control:
    root = ft.Column(expand=True)

    def draw() -> None:
        async def build() -> list[ft.Control]:
            today = date.today()
            items, rotation = await asyncio.gather(api.list_protocol_items(), api.get_injection_rotation())
            schedules = await asyncio.gather(*(api.get_protocol_schedule(item.id, today.isoformat()) for item in items))
            schedule: dict[str, ProtocolSchedule] = {
                item.id: entry for item, entry in zip(items, schedules, strict=True)
            }

            view = ft.ListView(expand=True, spacing=12, padding=16)
            view.controls.append(
                section_title(
                    "Протокол",
                    IconButton(ft.Icons.ADD, color=ACCENT, bg="transparent", on_click=lambda _: edit_item()),
                )
            )
            if not items:
                view.controls.append(
                    AppCard(
                        ft.Column(
                            [
                                ft.Icon(ft.Icons.MEDICATION_OUTLINED, size=36, color=ACCENT),
                                ft.Text("Протокол пуст", size=17, weight=ft.FontWeight.W_600),
                                ft.Text(
                                    "Добавьте первый препарат или добавку, чтобы отслеживать приёмы, остатки и ротацию.",
                                    size=13,
                                    color=TEXT_SECONDARY,
                                ),
                                PrimaryButton("Добавить препарат", icon=ft.Icons.ADD, on_click=lambda _: edit_item()),
                            ],
                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                            spacing=10,
                            tight=True,
                        )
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
                                                f"{time_text} · {item.planned_dose_value:g} {item.planned_dose_unit} · {item.route or '—'}",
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
                                    IconButton(
                                        ft.Icons.CHECK_CIRCLE if taken else ft.Icons.DONE,
                                        size=40,
                                        bg="transparent",
                                        color=SUCCESS if taken else ACCENT,
                                        on_click=lambda _, entry=item: log_form(entry),
                                    ),
                                ],
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                            on_click=lambda _, entry=item: detail(entry),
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
                        ft.Text(f"{log.date} {log.time[:5]} · {log.actual_dose_value:g} {log.actual_dose_unit}")
                        for log in logs
                    ] or [ft.Text("Нет записей", color=TEXT_SECONDARY)]
                    dialog = ft.AlertDialog(
                        title=ft.Text(zone),
                        content=ft.Column(rows, tight=True, scroll=ft.ScrollMode.AUTO),
                        actions=[
                            ft.TextButton("Закрыть", on_click=lambda _: page.pop_dialog()),
                            PrimaryButton(
                                "Добавить инъекцию",
                                icon=ft.Icons.ADD,
                                height=44,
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

            suggestion_label = ft.Text("", size=13, weight=ft.FontWeight.W_600, color=ACCENT)
            map_slot = ft.Container(content=BodyMap(rotation.zones, select_zone))

            def suggest_zone(_: ft.Event[ft.OutlinedButton]) -> None:
                map_slot.content = BodyMap(rotation.zones, select_zone, highlight=rotation.suggestion)
                suggestion_label.value = f"Рекомендованная зона: {rotation.suggestion}"
                map_slot.update()
                suggestion_label.update()
                show_snack(page, f"Рекомендована зона: {rotation.suggestion}")

            view.controls.append(
                AppCard(
                    ft.Column(
                        [
                            section_title(
                                "Инъекции",
                                SecondaryButton(
                                    "Авто-ротация",
                                    icon=ft.Icons.AUTORENEW,
                                    height=40,
                                    on_click=suggest_zone,
                                ),
                            ),
                            suggestion_label,
                            map_slot,
                            ft.Text(
                                "Зелёный — использована недавно (< 7 дней); жёлтый — давно; серый — ещё не было. "
                                "Нажмите на зону для истории.",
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
        actual = AppTextField(
            "Фактическая доза", value=f"{item.planned_dose_value:g}", keyboard_type=ft.KeyboardType.NUMBER
        )
        unit = ft.Dropdown(
            label="Единица",
            value=item.planned_dose_unit,
            options=[
                ft.dropdown.Option(value)
                for value in dict.fromkeys([item.planned_dose_unit, "mg", "ml", "mcg", "IU", "capsule"])
            ],
        )
        moment_value = datetime.now(tz=UTC).astimezone().time().replace(second=0, microsecond=0)
        moment = AppTextField("Время", value=moment_value.strftime("%H:%M"))
        moment.read_only = True

        def on_time(picked: time) -> None:
            nonlocal moment_value
            moment_value = picked
            moment.value = picked.strftime("%H:%M")
            moment.update()

        moment_row = ft.Row(
            [moment, IconButton(ft.Icons.SCHEDULE, size=44, on_click=lambda _: pick_time(page, moment_value, on_time))]
        )
        site = ft.Dropdown(
            label="Зона",
            value=preset_site if preset_site is not None else item.default_site,
            options=[ft.dropdown.Option(name) for name in ZONES],
            visible=item.category == "injection",
        )
        side = ft.Dropdown(
            label="Сторона",
            value=preset_side,
            options=[ft.dropdown.Option("left", "Левая"), ft.dropdown.Option("right", "Правая")],
            visible=item.category == "injection",
        )
        reaction = AppTextField("Реакция")
        reaction.visible = item.category == "injection"
        comment = AppTextField("Комментарий")
        comment.multiline = True

        async def submit(force: bool = False) -> None:
            try:
                dose_value = float((actual.value or "").replace(",", "."))
            except ValueError:
                show_snack(page, "Доза должна быть числом", error=True)
                return
            if dose_value <= 0 or not unit.value:
                show_snack(page, "Укажите положительную дозу и единицу", error=True)
                return
            try:
                await api.log_dose(
                    item.id,
                    {
                        "actual_dose_value": dose_value,
                        "actual_dose_unit": unit.value,
                        "time": moment_value.strftime("%H:%M"),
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
            except ApiError as exc:
                if exc.status == 409 and not force:
                    duplicate = ft.AlertDialog(
                        title=ft.Text("Повторный приём"),
                        content=ft.Text(f"{exc}. Записать ещё раз?"),
                        actions=[
                            ft.TextButton("Отмена", on_click=lambda _: page.pop_dialog()),
                            PrimaryButton(
                                "Записать",
                                height=44,
                                on_click=lambda _: (page.pop_dialog(), page.run_task(submit, True)),
                            ),
                        ],
                    )
                    page.show_dialog(duplicate)
                else:
                    show_snack(page, str(exc), error=True)

        confirm_button = PrimaryButton("Подтвердить", on_click=lambda _: submit_task(page, confirm_button, submit))
        dialog = ft.AlertDialog(
            title=ft.Text(item.name),
            content=ft.Column(
                [actual, unit, moment_row, site, side, reaction, comment], tight=True, scroll=ft.ScrollMode.AUTO
            ),
            actions=[ft.TextButton("Отмена", on_click=lambda _: page.pop_dialog()), confirm_button],
        )
        page.show_dialog(dialog)

    def detail(item: ProtocolItem) -> None:
        async def load_history() -> None:
            try:
                history = await api.get_protocol_item_history(item.id)
            except ApiError as exc:
                show_snack(page, str(exc), error=True)
                return
            stock = item.stock_remaining
            low = stock is not None and stock <= STOCK_WARNING_THRESHOLD
            stock_row = ft.Row(
                [
                    ft.Text(f"Остаток: {f'{stock:g} {item.planned_dose_unit}' if stock is not None else 'не ведётся'}"),
                    *([Chip("Заканчивается", WARNING, WARNING + "26")] if low else []),
                ],
                spacing=8,
            )
            dialog = ft.AlertDialog(
                title=ft.Text(item.name),
                content=ft.Column(
                    [
                        ft.Text(f"План: {item.planned_dose_value:g} {item.planned_dose_unit}"),
                        stock_row,
                        ft.Text("История", weight=ft.FontWeight.W_600),
                        *(
                            [
                                ft.Text(
                                    f"{entry.date} {entry.time[:5]} · {entry.actual_dose_value:g} {entry.actual_dose_unit}",
                                    size=12,
                                )
                                for entry in history[:8]
                            ]
                            or [ft.Text("История приёмов пуста", size=12, color=TEXT_SECONDARY)]
                        ),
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
        name = AppTextField("Название", value=existing.name if existing else "")
        category = ft.Dropdown(
            label="Категория",
            value=existing.category if existing else "supplement",
            options=[ft.dropdown.Option(value) for value in ["supplement", "drug", "topical", "injection"]],
        )
        dose = AppTextField(
            "Доза",
            value=f"{existing.planned_dose_value:g}" if existing else "",
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        unit = ft.Dropdown(
            label="Единица",
            value=existing.planned_dose_unit if existing else "mg",
            options=[ft.dropdown.Option(value) for value in ["mg", "ml", "mcg", "IU", "capsule", "portion"]],
        )
        times_list: list[str] = [value[:5] for value in existing.schedule_times] if existing else []
        times_wrap = ft.Row(wrap=True, spacing=6, run_spacing=6)

        def time_chips() -> list[ft.Control]:
            chips: list[ft.Control] = [
                ft.Container(
                    content=ft.Row(
                        [
                            ft.Text(value, size=12),
                            IconButton(
                                ft.Icons.CLOSE,
                                size=24,
                                icon_size=14,
                                bg="transparent",
                                on_click=lambda _, v=value: remove_time(v),
                            ),
                        ],
                        spacing=2,
                        tight=True,
                    ),
                    bgcolor=ACCENT + "1F",
                    border_radius=999,
                    padding=ft.Padding.only(left=10, right=2, top=2, bottom=2),
                )
                for value in times_list
            ]
            chips.append(IconButton(ft.Icons.ADD_ALARM, size=36, icon_size=18, on_click=lambda _: add_time()))
            return chips

        def render_times() -> None:
            times_wrap.controls = time_chips()
            times_wrap.update()

        def remove_time(value: str) -> None:
            if value in times_list:
                times_list.remove(value)
                render_times()

        def add_time() -> None:
            def on_pick(picked: time) -> None:
                text = picked.strftime("%H:%M")
                if text not in times_list:
                    times_list.append(text)
                    times_list.sort()
                    render_times()

            pick_time(page, time(8, 0), on_pick)

        weekdays_picker = ft.SegmentedButton(
            allow_multiple_selection=True,
            allow_empty_selection=True,
            selected=[str(day) for day in existing.weekdays] if existing else [],
            segments=[
                ft.Segment(value=str(index), label=ft.Text(label))
                for index, label in enumerate(WEEKDAY_LABELS, start=1)
            ],
            show_selected_icon=False,
        )
        route = ft.Dropdown(
            label="Путь",
            value=existing.route if existing else None,
            options=[ft.dropdown.Option(value) for value in ["oral", "im", "sc", "topical"]],
        )
        start_value = date.fromisoformat(existing.start_date) if existing else date.today()
        end_value: date | None = date.fromisoformat(existing.end_date) if existing and existing.end_date else None
        start_field = AppTextField("Начало", value=start_value.isoformat())
        start_field.read_only = True
        end_field = AppTextField("Конец (пусто = бессрочно)", value=end_value.isoformat() if end_value else "")
        end_field.read_only = True
        default_site = ft.Dropdown(
            label="Зона по умолчанию",
            value=existing.default_site if existing else None,
            options=[ft.dropdown.Option(zone) for zone in ZONES],
            visible=bool(existing and existing.category == "injection"),
        )
        stock = AppTextField(
            "Остаток",
            value=f"{existing.stock_remaining:g}" if existing and existing.stock_remaining is not None else "",
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        required = ft.Checkbox(label="Обязательный", value=existing.is_required if existing else True)

        def on_category(_: ft.Event[ft.Dropdown]) -> None:
            default_site.visible = category.value == "injection"
            default_site.update()

        category.on_select = on_category
        times_wrap.controls = time_chips()

        async def save() -> None:
            if not (name.value or "").strip():
                show_snack(page, "Введите название", error=True)
                return
            try:
                dose_value = float((dose.value or "").replace(",", "."))
            except ValueError:
                show_snack(page, "Доза должна быть числом", error=True)
                return
            if dose_value <= 0:
                show_snack(page, "Доза должна быть больше нуля", error=True)
                return
            try:
                stock_value = float(stock.value) if stock.value else None
            except ValueError:
                show_snack(page, "Остаток должен быть числом", error=True)
                return
            if stock_value is not None and stock_value < 0:
                show_snack(page, "Остаток не может быть отрицательным", error=True)
                return
            if end_value is not None and end_value < start_value:
                show_snack(page, "Дата окончания раньше даты начала", error=True)
                return
            payload: dict[str, JsonValue] = {
                "name": name.value.strip(),
                "category": category.value,
                "planned_dose_value": dose_value,
                "planned_dose_unit": unit.value,
                "schedule_times": [f"{value}:00" for value in times_list],
                "weekdays": [int(day) for day in sorted(weekdays_picker.selected or [], key=int)],
                "route": route.value,
                "default_site": default_site.value if category.value == "injection" else None,
                "start_date": start_value.isoformat(),
                "end_date": end_value.isoformat() if end_value else None,
                "stock_remaining": stock_value,
                "is_required": bool(required.value),
            }
            try:
                if existing:
                    await api.update_protocol_item(existing.id, payload)
                else:
                    await api.create_protocol_item(payload)
                page.pop_dialog()
                show_snack(page, "Препарат обновлён" if existing else "Препарат создан")
                draw()
            except ApiError as exc:
                show_snack(page, str(exc), error=True)

        def _set_date(picked: date | None, target: str) -> None:
            nonlocal start_value, end_value
            if target == "start" and picked is not None:
                start_value = picked
                start_field.value = picked.isoformat()
                start_field.update()
            elif target == "end":
                end_value = picked
                end_field.value = picked.isoformat() if picked else ""
                end_field.update()

        save_button = PrimaryButton("Сохранить", on_click=lambda _: submit_task(page, save_button, save))
        dialog = ft.AlertDialog(
            title=ft.Text("Препарат"),
            content=ft.Column(
                [
                    name,
                    category,
                    dose,
                    unit,
                    ft.Text("Время приёма (пусто = в течение дня)", size=12, color=TEXT_SECONDARY),
                    times_wrap,
                    ft.Text("Дни недели (пусто = ежедневно)", size=12, color=TEXT_SECONDARY),
                    weekdays_picker,
                    route,
                    ft.Row(
                        [
                            start_field,
                            IconButton(
                                ft.Icons.CALENDAR_MONTH,
                                size=44,
                                on_click=lambda _: pick_date(
                                    page,
                                    start_value,
                                    lambda d: _set_date(d, "start"),
                                ),
                            ),
                        ]
                    ),
                    ft.Row(
                        [
                            end_field,
                            IconButton(
                                ft.Icons.CALENDAR_MONTH,
                                size=44,
                                on_click=lambda _: pick_date(
                                    page,
                                    end_value or start_value,
                                    lambda d: _set_date(d, "end"),
                                ),
                            ),
                            ft.TextButton("Очистить", on_click=lambda _: _set_date(None, "end")),
                        ]
                    ),
                    default_site,
                    stock,
                    required,
                ],
                tight=True,
                scroll=ft.ScrollMode.AUTO,
            ),
            actions=[ft.TextButton("Отмена", on_click=lambda _: page.pop_dialog()), save_button],
        )
        page.show_dialog(dialog)

    draw()
    return root
