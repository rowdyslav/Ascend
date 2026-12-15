import asyncio
from collections.abc import Callable, Sequence
from contextlib import suppress
from datetime import date, timedelta

import flet as ft
from flet.controls.page import TaskFuture

from app.api_client import ApiClient, ApiError
from app.api_types import DailyDiary, Food, FoodEntry, MealWithEntries, Nutrients, RecentFood, Recipe, RecipeEntry
from app.components.buttons import IconButton, PrimaryButton, submit_task
from app.components.card import AppCard, section_title
from app.components.charts import bar_chart, line_chart
from app.components.inputs import AppTextField, pick_date
from app.components.progress import ProgressBar
from app.components.sheets import show_bottom_sheet
from app.theme import ACCENT, COLORS, PURPLE, SUCCESS, TEXT_SECONDARY, WARNING
from app.utils.async_loader import load_screen
from app.utils.constants import goals_for
from app.utils.feedback import show_snack

MEALS = [("breakfast", "Завтрак"), ("lunch", "Обед"), ("dinner", "Ужин"), ("snack", "Перекусы"), ("drinks", "Напитки")]
MEAL_LABELS = dict(MEALS)
PERIODS = [(7, "7 дней"), (30, "30 дней"), (90, "90 дней")]
_FAVORITES: dict[str, Food] = {}
_RECIPES: dict[str, Recipe] = {}


def nutrition_screen(page: ft.Page, api: ApiClient, navigate: Callable[[int], None]) -> ft.Control:
    selected_day = date.today()
    period_days = 7
    root = ft.Column(expand=True)
    recent_foods: list[RecentFood] = []
    meals_by_type: dict[str, MealWithEntries] = {}
    charts_slot = ft.Container()

    def get_favorites() -> dict[str, Food]:
        return dict(_FAVORITES)

    def set_favorites(value: dict[str, Food]) -> None:
        _FAVORITES.clear()
        _FAVORITES.update(value)

    def get_recipes() -> dict[str, Recipe]:
        return dict(_RECIPES)

    def set_recipes(value: dict[str, Recipe]) -> None:
        _RECIPES.clear()
        _RECIPES.update(value)

    async def ensure_meal(meal_type: str) -> str:
        existing = meals_by_type.get(meal_type)
        if existing is not None:
            return existing.id
        meal = await api.create_meal(selected_day.isoformat(), meal_type)
        meals_by_type[meal_type] = MealWithEntries.model_validate({**meal.model_dump(), "entries": []})
        return meal.id

    def _build_meal_cards(diary: DailyDiary) -> list[ft.Control]:
        cards: list[ft.Control] = []
        for meal_type, label in MEALS:
            meal = meals_by_type.get(meal_type)
            entries = meal.entries if meal else []
            rows: list[ft.Control] = []
            for entry in entries:
                food_name = entry.food.name if entry.food else "Удалённый продукт"
                nutrients = entry.nutrients
                rows.append(
                    ft.Row(
                        [
                            ft.Column(
                                [
                                    ft.Text(food_name, weight=ft.FontWeight.W_500),
                                    ft.Text(
                                        f"{entry.weight_g:.0f} г · {nutrients.kcal:.0f} ккал · "
                                        f"Б {nutrients.protein_g:.1f}/Ж {nutrients.fat_g:.1f}/У {nutrients.carbs_g:.1f}",
                                        size=12,
                                        color=TEXT_SECONDARY,
                                    ),
                                ],
                                expand=True,
                            ),
                            IconButton(
                                ft.Icons.DELETE_OUTLINE,
                                size=38,
                                bg="transparent",
                                on_click=lambda _, item=entry: page.run_task(delete_entry, item),
                            ),
                        ]
                    )
                )
            actions = ft.Row(
                [
                    IconButton(
                        ft.Icons.ADD,
                        size=38,
                        color=ACCENT,
                        bg="transparent",
                        on_click=lambda _, kind=meal_type: add_food(kind),
                    ),
                    IconButton(
                        ft.Icons.BOOKMARK_ADD_OUTLINED,
                        size=38,
                        color=PURPLE,
                        bg="transparent",
                        on_click=lambda _, kind=meal_type: page.run_task(save_recipe, kind),
                        disabled=not entries,
                    ),
                ]
            )
            cards.append(
                AppCard(
                    ft.Column(
                        [section_title(label, actions), *(rows or [ft.Text("Пока пусто", color=TEXT_SECONDARY)])],
                        spacing=10,
                        tight=True,
                    )
                )
            )
        return cards

    def open_date_picker() -> None:
        def on_pick(picked: date) -> None:
            nonlocal selected_day
            if picked != selected_day:
                selected_day = picked
                draw()

        pick_date(page, selected_day, on_pick)

    def shift_day(step: int) -> None:
        nonlocal selected_day
        selected_day += timedelta(days=step)
        draw()

    def draw() -> None:
        async def build() -> list[ft.Control]:
            nonlocal recent_foods
            diary, day_info = await asyncio.gather(
                api.get_daily_diary(selected_day.isoformat()), api.get_day(selected_day.isoformat())
            )
            day_type = day_info.day.day_type or "training"
            goals = goals_for(day_type)
            meals_by_type.clear()
            meals_by_type.update({meal.meal_type: meal for meal in diary.meals})

            recent_foods = []
            seen: set[str] = set()
            for meal in reversed(diary.meals):
                for entry in reversed(meal.entries):
                    food = entry.food
                    if food and food.id not in seen:
                        seen.add(food.id)
                        recent_foods.append(
                            RecentFood.model_validate(
                                {"id": food.id, "name": food.name, "kcal": entry.nutrients.get("kcal") or 0}
                            )
                        )

            view = ft.ListView(expand=True, spacing=12, padding=16)
            view.controls.append(
                section_title(
                    "Питание",
                    ft.Row(
                        [
                            IconButton(ft.Icons.CHEVRON_LEFT, size=36, on_click=lambda _: shift_day(-1)),
                            ft.TextButton(
                                f"{selected_day.strftime('%d.%m.%Y')} · {day_type}",
                                icon=ft.Icons.CALENDAR_MONTH,
                                on_click=lambda _: open_date_picker(),
                            ),
                            IconButton(ft.Icons.CHEVRON_RIGHT, size=36, on_click=lambda _: shift_day(1)),
                        ],
                        tight=True,
                        spacing=0,
                    ),
                )
            )

            progress_rows: list[ft.Control] = []
            labels = [
                ("Калории", "kcal", "ккал"),
                ("Белки", "protein_g", "г"),
                ("Жиры", "fat_g", "г"),
                ("Углеводы", "carbs_g", "г"),
                ("Клетчатка", "fiber_g", "г"),
                ("Вода", "water_ml", "мл"),
            ]
            for label, key, unit in labels:
                fact = diary.totals.get(key) or 0
                goal = goals.get(key, 0)
                over = fact > goal if goal else False
                progress_rows.append(
                    ft.Column(
                        [
                            ft.Row(
                                [
                                    ft.Text(label),
                                    ft.Text(
                                        f"{fact:.0f} / {goal:.0f} {unit}",
                                        color=WARNING if over else TEXT_SECONDARY,
                                        expand=True,
                                        text_align=ft.TextAlign.RIGHT,
                                    ),
                                ]
                            ),
                            ProgressBar(fact, goal, over_color=(WARNING if over else ACCENT)),
                        ],
                        spacing=4,
                    )
                )
            view.controls.append(
                AppCard(ft.Column([section_title("Дневные цели"), *progress_rows], spacing=10, tight=True))
            )

            breakdown_rows: list[ft.Control] = []
            for label, key, _unit in labels:
                fact = diary.totals.get(key) or 0
                goal = goals.get(key, 0)
                remaining = max(0, goal - fact)
                percent = round(fact / goal * 100, 1) if goal else 0
                color = WARNING if goal and fact > goal else (SUCCESS if goal and percent >= 90 else TEXT_SECONDARY)
                breakdown_rows.append(
                    ft.Row(
                        [
                            ft.Text(label, width=80, size=12, color=TEXT_SECONDARY),
                            ft.Text(f"{fact:.0f}", size=12, expand=True),
                            ft.Text(f"{goal:.0f}", size=12, expand=True),
                            ft.Text(f"{remaining:.0f}", size=12, expand=True),
                            ft.Text(f"{percent:.0f}%", size=12, color=color, width=44, text_align=ft.TextAlign.RIGHT),
                        ]
                    )
                )
            view.controls.append(
                AppCard(
                    ft.Column(
                        [
                            section_title("Раскладка по нутриентам"),
                            ft.Row(
                                [
                                    ft.Text("", width=80),
                                    ft.Text("Факт", size=11, color=TEXT_SECONDARY, expand=True),
                                    ft.Text("Цель", size=11, color=TEXT_SECONDARY, expand=True),
                                    ft.Text("Осталось", size=11, color=TEXT_SECONDARY, expand=True),
                                    ft.Text(
                                        "%", size=11, color=TEXT_SECONDARY, width=44, text_align=ft.TextAlign.RIGHT
                                    ),
                                ]
                            ),
                            *breakdown_rows,
                        ],
                        spacing=10,
                        tight=True,
                    )
                )
            )

            view.controls.extend(_build_meal_cards(diary))

            view.controls.append(
                ft.OutlinedButton(
                    "Копировать приёмы с другой даты", icon=ft.Icons.CONTENT_COPY, on_click=lambda _: copy_from_date()
                )
            )

            recipes = get_recipes()
            if recipes:
                recipe_rows: list[ft.Control] = []
                for name, recipe in recipes.items():
                    recipe_rows.append(
                        ft.Row(
                            [
                                ft.Column(
                                    [
                                        ft.Text(name, weight=ft.FontWeight.W_500),
                                        ft.Text(
                                            f"{len(recipe.entries)} позиций · {MEAL_LABELS.get(recipe.meal_type, recipe.meal_type)}",
                                            size=12,
                                            color=TEXT_SECONDARY,
                                        ),
                                    ],
                                    expand=True,
                                ),
                                IconButton(
                                    ft.Icons.ADD,
                                    size=38,
                                    color=ACCENT,
                                    bg="transparent",
                                    on_click=lambda _, value=name: page.run_task(apply_recipe, value),
                                ),
                                IconButton(
                                    ft.Icons.DELETE_OUTLINE,
                                    size=38,
                                    bg="transparent",
                                    on_click=lambda _, value=name: delete_recipe(value),
                                ),
                            ]
                        )
                    )
                view.controls.append(
                    AppCard(ft.Column([section_title("Мои рецепты"), *recipe_rows], spacing=10, tight=True))
                )

            periods = ft.Row(
                [
                    ft.SegmentedButton(
                        selected=[str(period_days)],
                        segments=[ft.Segment(value=str(days), label=ft.Text(text)) for days, text in PERIODS],
                        on_change=choose_period,
                        show_selected_icon=False,
                    ),
                ]
            )
            charts_slot.content = build_charts_placeholder()
            view.controls.append(
                AppCard(ft.Column([section_title("Графики", periods), charts_slot], spacing=10, tight=True))
            )
            page.run_task(refresh_charts)
            return [view]

        load_screen(page, build, root)

    def build_charts_placeholder() -> ft.Control:
        return ft.Container(
            height=380,
            content=ft.Shimmer(
                base_color=COLORS["bg_tertiary"],
                highlight_color=COLORS["bg_elevated"],
                expand=True,
                content=ft.Container(border_radius=12, bgcolor=COLORS["bg_tertiary"], margin=ft.Margin.only(top=40)),
            ),
        )

    async def refresh_charts() -> None:
        start = selected_day - timedelta(days=period_days - 1)
        try:
            trends = await api.get_nutrition_analytics(start.isoformat(), selected_day.isoformat())
        except ApiError as exc:
            charts_slot.content = ft.Text(str(exc), color=WARNING, size=12)
            with suppress(RuntimeError):
                charts_slot.update()
            return
        rows = trends.daily
        if not rows:
            charts_slot.content = ft.Container(
                height=120,
                alignment=ft.Alignment.CENTER,
                content=ft.Text("Нет данных за период — добавьте продукты в дневник", color=TEXT_SECONDARY, size=13),
            )
        else:
            averages = trends.averages
            over_count = len(trends.over_calorie_days)
            labels = [row.date[5:] for row in rows]
            charts_slot.content = ft.Column(
                [
                    ft.Text(
                        f"Среднее: {averages.kcal:.0f} ккал · Б {averages.protein_g:.0f} / "
                        f"Ж {averages.fat_g:.0f} / У {averages.carbs_g:.0f} г",
                        color=TEXT_SECONDARY,
                        size=12,
                    ),
                    ft.Text(
                        f"Дней выше лимита калорий: {over_count}", color=WARNING if over_count else SUCCESS, size=12
                    ),
                    ft.Text("Калории", size=12, weight=ft.FontWeight.W_600, color=TEXT_SECONDARY),
                    bar_chart({"Ккал": [row.kcal for row in rows]}, labels, height=170),
                    ft.Text("Макроэлементы, г", size=12, weight=ft.FontWeight.W_600, color=TEXT_SECONDARY),
                    line_chart(
                        {
                            "Белки": [row.protein_g for row in rows],
                            "Жиры": [row.fat_g for row in rows],
                            "Углеводы": [row.carbs_g for row in rows],
                        },
                        labels,
                        height=180,
                    ),
                ],
                spacing=6,
            )
        with suppress(RuntimeError):
            charts_slot.update()

    def choose_period(event: ft.Event[ft.SegmentedButton]) -> None:
        nonlocal period_days
        if not event.control.selected:
            return
        period_days = int(event.control.selected[0])
        charts_slot.content = build_charts_placeholder()
        charts_slot.update()
        page.run_task(refresh_charts)

    async def delete_entry(entry: FoodEntry) -> None:
        try:
            await api.delete_entry(entry.id)
            show_snack(page, "Запись удалена")
            draw()
        except ApiError as exc:
            show_snack(page, str(exc), error=True)

    def add_food(meal_type: str) -> None:
        search = AppTextField("Поиск продукта", autofocus=True)
        results = ft.Column(scroll=ft.ScrollMode.AUTO, height=260)
        mode_value = "search"
        search_seq = 0
        last_query: str | None = None
        pending: TaskFuture[None] | None = None
        current_items: list[Food | RecentFood] = []

        def render_items(items: Sequence[Food | RecentFood], empty_text: str) -> None:
            current_items[:] = items
            results.controls = [food_row(food) for food in items] or [
                ft.Container(content=ft.Text(empty_text, color=TEXT_SECONDARY), padding=16)
            ]
            with suppress(RuntimeError):
                results.update()

        def food_row(food: Food | RecentFood) -> ft.Control:
            is_fav = food.id in get_favorites()
            subtitle = f"{food.per_100g.kcal:.0f} ккал / 100 г" if isinstance(food, Food) else f"{food.kcal:.0f} ккал"
            return ft.Row(
                [
                    ft.ListTile(
                        title=ft.Text(food.name),
                        subtitle=ft.Text(subtitle),
                        on_click=lambda _, item=food: choose(item),
                        expand=True,
                    ),
                    IconButton(
                        ft.Icons.STAR if is_fav else ft.Icons.STAR_BORDER,
                        size=38,
                        color=WARNING if is_fav else TEXT_SECONDARY,
                        bg="transparent",
                        on_click=lambda _, item=food: toggle_favorite(item),
                    ),
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )

        def show_empty(text: str) -> None:
            results.controls = [ft.Container(content=ft.Text(text, color=TEXT_SECONDARY), padding=16)]
            with suppress(RuntimeError):
                results.update()

        async def run_search(query: str, seq: int, delay: float) -> None:
            nonlocal last_query
            try:
                if delay:
                    await asyncio.sleep(delay)
                if seq != search_seq:
                    return
                foods = await api.search_foods(query)
                if seq != search_seq:
                    return
                last_query = query
                render_items(foods, "Ничего не найдено")
            except asyncio.CancelledError:
                raise
            except ApiError as exc:
                if seq == search_seq:
                    show_empty(str(exc))

        def schedule_search(delay: float = 0.35) -> None:
            nonlocal search_seq, pending
            if mode_value != "search":
                return
            query = (search.value or "").strip()
            if query == last_query and delay > 0:
                return
            search_seq += 1
            if pending is not None and not pending.done():
                pending.cancel()
            pending = page.run_task(run_search, query, search_seq, delay)

        def on_search_change(_: ft.Event[ft.TextField]) -> None:
            schedule_search(0.35)

        def render_local() -> None:
            if mode_value == "favorites":
                render_items(list(get_favorites().values()), "Избранных нет — нажмите ★ у продукта")
            else:
                render_items(recent_foods, "В этот день ещё ничего не добавлено")

        def switch_mode(event: ft.Event[ft.SegmentedButton]) -> None:
            nonlocal mode_value, last_query
            if not event.control.selected:
                return
            mode_value = event.control.selected[0]
            search_row.visible = mode_value == "search"
            search_row.update()
            if mode_value == "search":
                last_query = None
                schedule_search(0.0)
            else:
                if pending is not None and not pending.done():
                    pending.cancel()
                render_local()

        def toggle_favorite(food: Food | RecentFood) -> None:
            favorites = get_favorites()
            if food.id in favorites:
                favorites.pop(food.id)
                show_snack(page, "Убрано из избранного")
            else:
                per_100g = food.per_100g if isinstance(food, Food) else Nutrients.model_validate({"kcal": food.kcal})
                favorites[food.id] = Food.model_validate({"id": food.id, "name": food.name, "per_100g": per_100g})
                show_snack(page, "Добавлено в избранное")
            set_favorites(favorites)
            render_items(current_items, "Список пуст")

        def choose(food: Food | RecentFood) -> None:
            grams = AppTextField("Вес, г", value="100", keyboard_type=ft.KeyboardType.NUMBER)

            async def save() -> None:
                try:
                    weight = float((grams.value or "").replace(",", "."))
                except ValueError:
                    show_snack(page, "Вес порции должен быть числом", error=True)
                    return
                if weight <= 0:
                    show_snack(page, "Вес порции должен быть больше нуля", error=True)
                    return
                try:
                    meal_id = await ensure_meal(meal_type)
                    await api.add_meal_entry(meal_id, food.id, weight)
                    page.pop_dialog()
                    page.pop_dialog()
                    show_snack(page, f"Добавлено: {food.name}")
                    draw()
                except ApiError as exc:
                    show_snack(page, str(exc), error=True)

            add_button = PrimaryButton("Добавить", on_click=lambda _: submit_task(page, add_button, save))
            weight_sheet = ft.Column(
                [
                    ft.Text(food.name, size=18, weight=ft.FontWeight.BOLD),
                    ft.Text("Нутриенты будут пересчитаны под вес порции автоматически.", size=12, color=TEXT_SECONDARY),
                    grams,
                    add_button,
                ],
                tight=True,
            )
            show_bottom_sheet(page, weight_sheet)

        def manual(_: ft.Event[ft.TextButton]) -> None:
            name = AppTextField("Название")
            kcal = AppTextField("Ккал / 100 г", keyboard_type=ft.KeyboardType.NUMBER)
            protein = AppTextField("Белки / 100 г", keyboard_type=ft.KeyboardType.NUMBER, value="0")
            fat = AppTextField("Жиры / 100 г", keyboard_type=ft.KeyboardType.NUMBER, value="0")
            carbs = AppTextField("Углеводы / 100 г", keyboard_type=ft.KeyboardType.NUMBER, value="0")

            async def create() -> None:
                if not (name.value or "").strip():
                    show_snack(page, "Введите название продукта", error=True)
                    return
                try:
                    food = await api.create_food(
                        {
                            "name": name.value.strip(),
                            "per_100g": {
                                "kcal": float((kcal.value or "").replace(",", ".")),
                                "protein_g": float(protein.value or 0),
                                "fat_g": float(fat.value or 0),
                                "carbs_g": float(carbs.value or 0),
                            },
                        }
                    )
                    page.pop_dialog()
                    show_snack(page, "Продукт создан")
                    choose(food)
                except ValueError:
                    show_snack(page, "Калории и макроэлементы должны быть числами", error=True)
                except ApiError as exc:
                    show_snack(page, str(exc), error=True)

            create_button = PrimaryButton("Создать", on_click=lambda _: submit_task(page, create_button, create))
            dialog = ft.AlertDialog(
                title=ft.Text("Создать продукт"),
                content=ft.Column([name, kcal, protein, fat, carbs], tight=True, scroll=ft.ScrollMode.AUTO),
                actions=[ft.TextButton("Отмена", on_click=lambda _: page.pop_dialog()), create_button],
            )
            page.show_dialog(dialog)

        search.on_change = on_search_change
        search.on_submit = lambda _: schedule_search(0.0)
        mode_buttons = ft.Row(
            [
                ft.SegmentedButton(
                    selected=[mode_value],
                    segments=[
                        ft.Segment(value="search", label=ft.Text("Поиск")),
                        ft.Segment(value="favorites", label=ft.Text("Избранные")),
                        ft.Segment(value="recents", label=ft.Text("Недавние")),
                    ],
                    on_change=switch_mode,
                    show_selected_icon=False,
                )
            ]
        )
        search_row = ft.Row([search, IconButton(ft.Icons.SEARCH, size=42, on_click=lambda _: schedule_search(0.0))])
        sheet_content = ft.Column(
            [
                ft.Text(f"Добавить · {MEAL_LABELS.get(meal_type, meal_type)}", size=20, weight=ft.FontWeight.BOLD),
                mode_buttons,
                search_row,
                ft.TextButton("Создать вручную", on_click=manual),
                results,
            ],
            tight=True,
        )
        show_bottom_sheet(page, sheet_content)
        schedule_search(0.0)

    async def save_recipe(meal_type: str) -> None:
        name = AppTextField("Название рецепта", autofocus=True)

        async def save() -> None:
            recipe_name = (name.value or "").strip()
            if not recipe_name:
                show_snack(page, "Введите название", error=True)
                return
            meal = meals_by_type.get(meal_type)
            entries = meal.entries if meal else []
            if not entries:
                show_snack(page, "В приёме пищи нет продуктов", error=True)
                return
            recipes = get_recipes()
            recipes[recipe_name] = Recipe(
                meal_type=meal_type,
                entries=[
                    RecipeEntry(
                        food_id=entry.food_id,
                        weight_g=entry.weight_g,
                        name=entry.food.name if entry.food else "Продукт",
                    )
                    for entry in entries
                ],
            )
            set_recipes(recipes)
            page.pop_dialog()
            show_snack(page, "Рецепт сохранён")
            draw()

        save_button = PrimaryButton("Сохранить", on_click=lambda _: submit_task(page, save_button, save))
        dialog = ft.AlertDialog(
            title=ft.Text("Сохранить приём как рецепт"),
            content=ft.Column([name], tight=True),
            actions=[ft.TextButton("Отмена", on_click=lambda _: page.pop_dialog()), save_button],
        )
        page.show_dialog(dialog)

    async def apply_recipe(recipe_name: str) -> None:
        recipe = get_recipes().get(recipe_name)
        if not recipe or not recipe.entries:
            return
        total = len(recipe.entries)
        bar = ft.ProgressBar(value=0, color=ACCENT)
        status = ft.Text(f"Добавление 0 из {total}…", size=12, color=TEXT_SECONDARY)
        progress_dialog = ft.AlertDialog(
            title=ft.Text(f"Рецепт «{recipe_name}»"),
            content=ft.Column([bar, status], tight=True),
            actions=[],
        )
        page.show_dialog(progress_dialog)
        try:
            meal_id = await ensure_meal(recipe.meal_type)
            for index, entry in enumerate(recipe.entries, start=1):
                await api.add_meal_entry(meal_id, entry.food_id, entry.weight_g)
                bar.value = index / total
                status.value = f"Добавление {index} из {total}…"
                with suppress(RuntimeError):
                    progress_dialog.update()
            page.pop_dialog()
            show_snack(page, f"Рецепт «{recipe_name}» добавлен ({total} поз.)")
            draw()
        except ApiError as exc:
            page.pop_dialog()
            show_snack(page, str(exc), error=True)
            draw()

    def delete_recipe(recipe_name: str) -> None:
        recipes = get_recipes()
        if recipes.pop(recipe_name, None) is not None:
            set_recipes(recipes)
            show_snack(page, "Рецепт удалён")
            draw()

    def copy_from_date() -> None:
        source_day = selected_day - timedelta(days=1)
        date_label = ft.Text(source_day.strftime("%d.%m.%Y"))
        bar = ft.ProgressBar(value=0, color=ACCENT, visible=False)
        status = ft.Text("", size=12, color=TEXT_SECONDARY)

        def pick_source() -> None:
            def on_pick(picked: date) -> None:
                nonlocal source_day
                source_day = picked
                date_label.value = picked.strftime("%d.%m.%Y")
                date_label.update()

            pick_date(page, source_day, on_pick, last_date=date.today())

        async def run() -> None:
            try:
                source = await api.list_meals(source_day.isoformat())
                if not source:
                    show_snack(page, "На выбранную дату приёмов нет", error=True)
                    return
                entries_by_meal = await asyncio.gather(*(api.list_meal_entries(meal.id) for meal in source))
                total = sum(len(items) for items in entries_by_meal)
                if total == 0:
                    show_snack(page, "В приёмах за эту дату нет продуктов", error=True)
                    return
                bar.visible = True
                copied = 0
                for source_meal, entries in zip(source, entries_by_meal, strict=True):
                    destination_id = await ensure_meal(source_meal.meal_type)
                    for entry in entries:
                        await api.add_meal_entry(destination_id, entry.food_id, entry.weight_g)
                        copied += 1
                        bar.value = copied / total
                        status.value = f"Скопировано {copied} из {total}…"
                        with suppress(RuntimeError):
                            bar.update()
                            status.update()
                page.pop_dialog()
                show_snack(page, f"Скопировано записей: {copied}")
                draw()
            except ApiError as exc:
                show_snack(page, str(exc), error=True)

        copy_button = PrimaryButton("Копировать", on_click=lambda _: submit_task(page, copy_button, run))
        dialog = ft.AlertDialog(
            title=ft.Text("Копировать приёмы"),
            content=ft.Column(
                [
                    ft.Row(
                        [
                            date_label,
                            ft.TextButton(
                                "Изменить дату", icon=ft.Icons.CALENDAR_MONTH, on_click=lambda _: pick_source()
                            ),
                        ]
                    ),
                    bar,
                    status,
                ],
                tight=True,
            ),
            actions=[ft.TextButton("Отмена", on_click=lambda _: page.pop_dialog()), copy_button],
        )
        page.show_dialog(dialog)

    draw()
    return root
