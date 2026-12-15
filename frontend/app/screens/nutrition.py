from collections.abc import Callable
from datetime import date, timedelta

import flet as ft

from app.api_client import ApiClient, ApiError
from app.api_types import DailyDiary, Food, FoodEntry, Nutrients, RecentFood, Recipe, RecipeEntry
from app.components.card import AppCard, section_title
from app.components.charts import line_chart
from app.components.progress import ProgressBar
from app.components.sheets import show_bottom_sheet
from app.theme import ACCENT, PURPLE, SUCCESS, TEXT_SECONDARY, WARNING
from app.utils.async_loader import load_screen
from app.utils.constants import goals_for
from app.utils.feedback import show_snack

MEALS = [("breakfast", "Завтрак"), ("lunch", "Обед"), ("dinner", "Ужин"), ("snack", "Перекусы"), ("drinks", "Напитки")]
PERIODS = [(7, "7 дней"), (30, "30 дней"), (90, "90 дней")]
_FAVORITES: dict[str, Food] = {}
_RECIPES: dict[str, Recipe] = {}


def nutrition_screen(page: ft.Page, api: ApiClient, navigate: Callable[[int], None]) -> ft.Control:
    selected_day = date.today()
    period_days = 7
    root = ft.Column(expand=True)
    recent_foods: list[RecentFood] = []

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

    def _build_meal_cards(diary: DailyDiary) -> list[ft.Control]:
        cards: list[ft.Control] = []
        for meal_type, label in MEALS:
            meal = next((m for m in diary.meals if m.meal_type == meal_type), None)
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
                                        f"{entry.weight_g:.0f} г · {nutrients.kcal:.0f} ккал · Б {nutrients.protein_g:.1f}/Ж {nutrients.fat_g:.1f}/У {nutrients.carbs_g:.1f}",
                                        size=12,
                                        color=TEXT_SECONDARY,
                                    ),
                                ],
                                expand=True,
                            ),
                            ft.IconButton(
                                ft.Icons.DELETE_OUTLINE,
                                tooltip="Удалить",
                                on_click=lambda _, item=entry: page.run_task(delete_entry, item),
                            ),
                        ]
                    )
                )
            actions = ft.Row(
                [
                    ft.IconButton(
                        ft.Icons.ADD,
                        icon_color=ACCENT,
                        tooltip="Добавить продукт",
                        on_click=lambda _, kind=meal_type: add_food(kind),
                    ),
                    ft.IconButton(
                        ft.Icons.BOOKMARK_ADD_OUTLINED,
                        icon_color=PURPLE,
                        tooltip="Сохранить как рецепт",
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

    def draw() -> None:
        async def build() -> list[ft.Control]:
            nonlocal recent_foods
            try:
                diary = await api.get_daily_diary(selected_day.isoformat())
                day_info = await api.get_day(selected_day.isoformat())
            except ApiError as exc:
                return [ft.Text(str(exc))]
            day_type = day_info.day.day_type or "training"
            goals = goals_for(day_type)

            recent_foods = []
            for meal in diary.meals:
                for entry in meal.entries:
                    food = entry.food
                    if food and food.id not in {f.id for f in recent_foods}:
                        recent_foods.append(
                            RecentFood.model_validate(
                                {"id": food.id, "name": food.name, "kcal": entry.nutrients.get("kcal") or 0}
                            )
                        )

            view = ft.ListView(expand=True, spacing=12, padding=16)
            view.controls.append(
                section_title(
                    "Питание", ft.Text(f"{selected_day.strftime('%d.%m.%Y')} · {day_type}", color=TEXT_SECONDARY)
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
                    "Копировать приёмы с другой даты", icon=ft.Icons.CONTENT_COPY, on_click=copy_from_date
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
                                            f"{len(recipe.entries)} позиций · {recipe.meal_type}",
                                            size=12,
                                            color=TEXT_SECONDARY,
                                        ),
                                    ],
                                    expand=True,
                                ),
                                ft.IconButton(
                                    ft.Icons.ADD,
                                    icon_color=ACCENT,
                                    tooltip="Добавить в приём",
                                    on_click=lambda _, value=name: page.run_task(apply_recipe, value),
                                ),
                                ft.IconButton(
                                    ft.Icons.DELETE_OUTLINE,
                                    tooltip="Удалить рецепт",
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
            view.controls.append(
                AppCard(ft.Column([section_title("Графики", periods), await charts_view()], spacing=10, tight=True))
            )

            return [view]

        load_screen(page, build, root)

    async def charts_view() -> ft.Control:
        try:
            end = selected_day
            start = end - timedelta(days=period_days - 1)
            trends = await api.get_nutrition_analytics(start.isoformat(), end.isoformat())
            rows = trends.daily
            if not rows:
                return ft.Text("Нет данных за период", color=TEXT_SECONDARY)
            averages = trends.averages
            over_count = len(trends.over_calorie_days)
            return ft.Column(
                [
                    ft.Text(
                        f"Среднее: {averages.kcal:.0f} ккал · Б {averages.protein_g:.0f} / Ж {averages.fat_g:.0f} / У {averages.carbs_g:.0f} г",
                        color=TEXT_SECONDARY,
                        size=12,
                    ),
                    ft.Text(
                        f"Дней выше лимита калорий: {over_count}", color=WARNING if over_count else SUCCESS, size=12
                    ),
                    line_chart(
                        {
                            "Ккал": [row.kcal for row in rows],
                            "Белок": [row.protein_g for row in rows],
                            "Жиры": [row.fat_g for row in rows],
                            "Углеводы": [row.carbs_g for row in rows],
                        },
                        [row.date[5:] for row in rows],
                    ),
                ],
                spacing=6,
            )
        except ApiError:
            return ft.Text("Не удалось загрузить графики", color=TEXT_SECONDARY)

    def choose_period(event: ft.Event[ft.SegmentedButton]) -> None:
        nonlocal period_days
        period_days = int(event.control.selected[0])
        draw()

    async def delete_entry(entry: FoodEntry) -> None:
        try:
            await api.delete_entry(entry.id)
            draw()
        except ApiError as exc:
            show_snack(page, str(exc), True)

    def add_food(meal_type: str) -> None:
        search = ft.TextField(label="Поиск продукта", autofocus=True)
        results = ft.Column(scroll=ft.ScrollMode.AUTO, height=250)
        mode_value = "search"

        def food_row(food: Food | RecentFood) -> ft.Control:
            favorites = get_favorites()
            is_fav = food.id in favorites
            subtitle = f"{food.per_100g.kcal:.0f} ккал / 100 г" if isinstance(food, Food) else f"{food.kcal:.0f} ккал"
            return ft.Row(
                [
                    ft.ListTile(
                        title=ft.Text(food.name),
                        subtitle=ft.Text(subtitle),
                        on_click=lambda _, item=food: choose(item),
                        expand=True,
                    ),
                    ft.IconButton(
                        ft.Icons.STAR if is_fav else ft.Icons.STAR_BORDER,
                        icon_color=WARNING if is_fav else TEXT_SECONDARY,
                        tooltip="В избранное",
                        on_click=lambda _, item=food: toggle_favorite(item),
                    ),
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )

        async def render_results() -> None:
            if mode_value == "search":
                try:
                    foods = await api.search_foods(search.value or "")
                    results.controls = [food_row(food) for food in foods]
                except ApiError as exc:
                    show_snack(page, str(exc), True)
            elif mode_value == "favorites":
                favorites = get_favorites()
                results.controls = [food_row(food) for food in favorites.values()] or [
                    ft.Text("Избранных нет — нажмите ★ у продукта", color=TEXT_SECONDARY)
                ]
            else:
                results.controls = [food_row(food) for food in recent_foods] or [
                    ft.Text("Сегодня ещё ничего не ели", color=TEXT_SECONDARY)
                ]
            page.update()

        def switch_mode(value: str) -> None:
            nonlocal mode_value
            mode_value = value
            page.run_task(render_results)

        def toggle_favorite(food: Food | RecentFood) -> None:
            favorites = get_favorites()
            if food.id in favorites:
                favorites.pop(food.id)
            else:
                per_100g = food.per_100g if isinstance(food, Food) else Nutrients.model_validate({"kcal": food.kcal})
                favorites[food.id] = Food.model_validate({"id": food.id, "name": food.name, "per_100g": per_100g})
            set_favorites(favorites)
            page.run_task(render_results)

        def choose(food: Food | RecentFood) -> None:
            grams = ft.TextField(label="Вес, г", value="100", keyboard_type=ft.KeyboardType.NUMBER)

            async def save(_: ft.Event[ft.Button]) -> None:
                try:
                    meal = await api.create_meal(selected_day.isoformat(), meal_type)
                    await api.add_meal_entry(meal.id, food.id, float(grams.value or ""))
                    page.pop_dialog()
                    page.pop_dialog()
                    draw()
                except (TypeError, ValueError, ApiError) as exc:
                    show_snack(page, str(exc), True)

            weight_sheet = ft.Column(
                [
                    ft.Text(food.name, size=18, weight=ft.FontWeight.BOLD),
                    ft.Text("Нутриенты будут пересчитаны под вес порции автоматически.", size=12, color=TEXT_SECONDARY),
                    grams,
                    ft.FilledButton("Добавить", on_click=lambda e: page.run_task(save, e), height=48),
                ],
                tight=True,
            )
            show_bottom_sheet(page, weight_sheet)

        def manual(_: ft.Event[ft.TextButton]) -> None:
            name = ft.TextField(label="Название")
            kcal = ft.TextField(label="Ккал / 100 г", keyboard_type=ft.KeyboardType.NUMBER)
            protein = ft.TextField(label="Белки / 100 г", keyboard_type=ft.KeyboardType.NUMBER, value="0")
            fat = ft.TextField(label="Жиры / 100 г", keyboard_type=ft.KeyboardType.NUMBER, value="0")
            carbs = ft.TextField(label="Углеводы / 100 г", keyboard_type=ft.KeyboardType.NUMBER, value="0")

            async def create(_: ft.Event[ft.Button]) -> None:
                try:
                    food = await api.create_food(
                        {
                            "name": name.value,
                            "per_100g": {
                                "kcal": float(kcal.value or ""),
                                "protein_g": float(protein.value or ""),
                                "fat_g": float(fat.value or ""),
                                "carbs_g": float(carbs.value or ""),
                            },
                        }
                    )
                    page.pop_dialog()
                    choose(food)
                except (TypeError, ValueError, ApiError) as exc:
                    show_snack(page, str(exc), True)

            dialog = ft.AlertDialog(
                title=ft.Text("Создать продукт"),
                content=ft.Column([name, kcal, protein, fat, carbs], tight=True),
                actions=[
                    ft.TextButton("Отмена", on_click=lambda _: page.pop_dialog()),
                    ft.FilledButton("Создать", on_click=lambda e: page.run_task(create, e)),
                ],
            )
            page.show_dialog(dialog)

        mode_buttons = ft.Row(
            [
                ft.FilledTonalButton("Поиск", on_click=lambda _: switch_mode("search")),
                ft.FilledTonalButton("Избранные", on_click=lambda _: switch_mode("favorites")),
                ft.FilledTonalButton("Недавние", on_click=lambda _: switch_mode("recents")),
            ],
            scroll=ft.ScrollMode.AUTO,
        )
        sheet_content = ft.Column(
            [
                ft.Text("Добавить продукт", size=20, weight=ft.FontWeight.BOLD),
                mode_buttons,
                ft.Row([search, ft.IconButton(ft.Icons.SEARCH, on_click=lambda _: page.run_task(render_results))]),
                ft.TextButton("Создать вручную", on_click=manual),
                results,
            ],
            tight=True,
        )
        show_bottom_sheet(page, sheet_content)
        page.run_task(render_results)

    async def save_recipe(meal_type: str) -> None:
        name = ft.TextField(label="Название рецепта", autofocus=True)

        async def save(_: ft.Event[ft.Button]) -> None:
            recipe_name = name.value
            if not recipe_name:
                show_snack(page, "Введите название", True)
                return
            try:
                meals = {item.meal_type: item for item in await api.list_meals(selected_day.isoformat())}
                meal = meals.get(meal_type)
                entries = await api.list_meal_entries(meal.id) if meal else []
            except ApiError as exc:
                show_snack(page, str(exc), True)
                return
            recipes = get_recipes()
            recipes[recipe_name] = Recipe.model_validate(
                {
                    "meal_type": meal_type,
                    "entries": [
                        RecipeEntry.model_validate(
                            {
                                "food_id": entry.food_id,
                                "weight_g": entry.weight_g,
                                "name": entry.food.name if entry.food else "Продукт",
                            }
                        )
                        for entry in entries
                    ],
                }
            )
            set_recipes(recipes)
            page.pop_dialog()
            show_snack(page, "Рецепт сохранён")
            draw()

        dialog = ft.AlertDialog(
            title=ft.Text("Сохранить приём как рецепт"),
            content=ft.Column([name], tight=True),
            actions=[
                ft.TextButton("Отмена", on_click=lambda _: page.pop_dialog()),
                ft.FilledButton("Сохранить", on_click=lambda e: page.run_task(save, e)),
            ],
        )
        page.show_dialog(dialog)

    async def apply_recipe(recipe_name: str) -> None:
        recipes = get_recipes()
        recipe = recipes.get(recipe_name)
        if not recipe:
            return
        try:
            meal = await api.create_meal(selected_day.isoformat(), recipe.meal_type)
            for entry in recipe.entries:
                await api.add_meal_entry(meal.id, entry.food_id, entry.weight_g)
            show_snack(page, f"Рецепт «{recipe_name}» добавлен")
            draw()
        except ApiError as exc:
            show_snack(page, str(exc), True)

    def delete_recipe(recipe_name: str) -> None:
        recipes = get_recipes()
        recipes.pop(recipe_name, None)
        set_recipes(recipes)
        draw()

    def copy_from_date(_: ft.Event[ft.OutlinedButton]) -> None:
        source_field = ft.TextField(label="Дата (ГГГГ-ММ-ДД)", value=(selected_day - timedelta(days=1)).isoformat())

        async def run(_: ft.Event[ft.Button]) -> None:
            try:
                source_day = date.fromisoformat(source_field.value or "")
            except ValueError:
                show_snack(page, "Неверный формат даты", True)
                return
            try:
                source = await api.list_meals(source_day.isoformat())
                copied = 0
                for source_meal in source:
                    destination = await api.create_meal(selected_day.isoformat(), source_meal.meal_type)
                    entries = await api.list_meal_entries(source_meal.id)
                    for entry in entries:
                        await api.add_meal_entry(destination.id, entry.food_id, entry.weight_g)
                        copied += 1
                page.pop_dialog()
                show_snack(page, f"Скопировано записей: {copied}" if copied else "На эту дату приёмов нет")
                draw()
            except ApiError as exc:
                show_snack(page, str(exc), True)

        dialog = ft.AlertDialog(
            title=ft.Text("Копировать приёмы"),
            content=ft.Column([source_field], tight=True),
            actions=[
                ft.TextButton("Отмена", on_click=lambda _: page.pop_dialog()),
                ft.FilledButton("Копировать", on_click=lambda e: page.run_task(run, e)),
            ],
        )
        page.show_dialog(dialog)

    draw()
    return root
