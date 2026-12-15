import math
from collections.abc import Iterable

import flet as ft
from flet_charts import (
    BarChart,
    BarChartGroup,
    BarChartRod,
    BarChartRodTooltip,
    BarChartTooltip,
    ChartAxis,
    ChartAxisLabel,
    ChartCirclePoint,
    ChartGridLines,
    LineChart,
    LineChartData,
    LineChartDataPoint,
    LineChartDataPointTooltip,
    LineChartTooltip,
    PieChart,
    PieChartSection,
)

from app.theme import ACCENT, BORDER, COLORS, PURPLE, SUCCESS, SURFACE, TEXT, TEXT_SECONDARY, WARNING

CHART_COLORS = [ACCENT, PURPLE, WARNING, SUCCESS]


def _empty(height: int) -> ft.Container:
    return ft.Container(
        height=height,
        alignment=ft.Alignment.CENTER,
        content=ft.Text("Нет данных за период", size=13, color=TEXT_SECONDARY),
    )


def _fmt(value: float) -> str:
    if abs(value) < 100 and not value.is_integer():
        return f"{value:.1f}"
    return f"{value:,.0f}".replace(",", " ")


def _x_axis(labels: list[str]) -> ChartAxis:
    count = len(labels)
    step = max(1, math.ceil(count / 5))
    ticks = sorted({*range(0, count, step), count - 1})
    return ChartAxis(
        show_labels=True,
        label_size=26,
        label_spacing=step,
        labels=[
            ChartAxisLabel(
                value=i,
                label=ft.Text(labels[i], size=10, color=TEXT_SECONDARY, text_align=ft.TextAlign.CENTER),
            )
            for i in ticks
        ],
    )


def _y_axis(values: list[float], unit: str) -> tuple[ChartAxis, float, float]:
    low, high = min(values), max(values)
    pad = (high - low) * 0.12 or max(abs(high) * 0.1, 1.0)
    min_y = max(0.0, low - pad) if low >= 0 else low - pad
    max_y = high + pad
    step = (max_y - min_y) / 4
    axis = ChartAxis(
        show_labels=True,
        label_size=42,
        label_spacing=step,
        labels=[
            ChartAxisLabel(
                value=min_y + step * i,
                label=ft.Text(f"{_fmt(min_y + step * i)}{unit}", size=10, color=TEXT_SECONDARY),
            )
            for i in range(5)
        ],
    )
    return axis, min_y, max_y


def line_chart(
    series: dict[str, Iterable[float | None]], labels: list[str], height: int = 210, unit: str = ""
) -> ft.Control:
    rows = [(name, list(values)) for name, values in series.items()]
    all_values = [value for _, values in rows for value in values if value is not None]
    if not labels or not all_values:
        return _empty(height)

    left_axis, min_y, max_y = _y_axis(all_values, unit)
    data_series: list[LineChartData] = []
    for index, (name, values) in enumerate(rows):
        color = CHART_COLORS[index % len(CHART_COLORS)]
        points = [
            LineChartDataPoint(
                x=i,
                y=value,
                tooltip=LineChartDataPointTooltip(
                    text=f"{name}: {_fmt(value)}{unit}\n{labels[i] if i < len(labels) else i}",
                    text_style=ft.TextStyle(size=12, color=TEXT),
                ),
            )
            for i, value in enumerate(values)
            if value is not None
        ]
        if points:
            data_series.append(
                LineChartData(
                    points=points,
                    color=color,
                    stroke_width=2.5,
                    curved=len(points) > 2,
                    prevent_curve_over_shooting=True,
                    rounded_stroke_cap=True,
                    point=ChartCirclePoint(color=color, radius=3),
                    below_line_gradient=(
                        ft.LinearGradient(
                            begin=ft.Alignment.TOP_CENTER,
                            end=ft.Alignment.BOTTOM_CENTER,
                            colors=[color + "38", color + "00"],
                        )
                        if len(rows) == 1
                        else None
                    ),
                )
            )

    return LineChart(
        data_series=data_series,
        min_x=0,
        max_x=max(len(labels) - 1, 1),
        min_y=min_y,
        max_y=max_y,
        baseline_y=min_y,
        left_axis=left_axis,
        bottom_axis=_x_axis(labels),
        top_axis=ChartAxis(show_labels=False),
        right_axis=ChartAxis(show_labels=False),
        horizontal_grid_lines=ChartGridLines(color=BORDER, width=1),
        tooltip=LineChartTooltip(
            bgcolor=COLORS["bg_elevated"],
            border_radius=8,
            fit_inside_horizontally=True,
            fit_inside_vertically=True,
            max_width=180,
        ),
        interactive=True,
        height=height,
    )


def bar_chart(series: dict[str, Iterable[float]], labels: list[str], height: int = 190, unit: str = "") -> ft.Control:
    rows = [(name, list(values)) for name, values in series.items()]
    count = len(labels)
    all_values = [value for _, values in rows for value in values]
    if not count or not all_values:
        return _empty(height)

    left_axis, min_y, max_y = _y_axis([0.0, *all_values], unit)
    multi = len(rows) > 1
    groups: list[BarChartGroup] = []
    for i in range(count):
        rods: list[BarChartRod] = []
        for index, (name, values) in enumerate(rows):
            if i >= len(values):
                continue
            color = CHART_COLORS[index % len(CHART_COLORS)]
            value = max(values[i], 0.0)
            rods.append(
                BarChartRod(
                    from_y=0,
                    to_y=value,
                    width=9 if multi else 18,
                    color=color,
                    border_radius=ft.BorderRadius.only(top_left=4, top_right=4),
                    gradient=(
                        ft.LinearGradient(
                            begin=ft.Alignment.TOP_CENTER,
                            end=ft.Alignment.BOTTOM_CENTER,
                            colors=[color, color + "73"],
                        )
                        if not multi
                        else None
                    ),
                    tooltip=BarChartRodTooltip(
                        text=f"{name}: {_fmt(value)}{unit}\n{labels[i]}",
                        text_style=ft.TextStyle(size=12, color=TEXT),
                    ),
                )
            )
        groups.append(BarChartGroup(x=i, rods=rods, spacing=2))

    return BarChart(
        groups=groups,
        group_alignment=ft.MainAxisAlignment.SPACE_AROUND,
        min_y=min_y,
        max_y=max_y,
        baseline_y=0,
        left_axis=left_axis,
        bottom_axis=_x_axis(labels),
        top_axis=ChartAxis(show_labels=False),
        right_axis=ChartAxis(show_labels=False),
        horizontal_grid_lines=ChartGridLines(color=BORDER, width=1),
        tooltip=BarChartTooltip(
            bgcolor=COLORS["bg_elevated"],
            border_radius=8,
            fit_inside_horizontally=True,
            fit_inside_vertically=True,
        ),
        interactive=True,
        height=height,
    )


def pie_chart(values: dict[str, float], height: int = 220) -> ft.Control:
    cleaned = {name: value for name, value in values.items() if value > 0}
    total = sum(cleaned.values())
    if total <= 0:
        return _empty(height)

    sections: list[PieChartSection] = []
    legend: list[ft.Control] = []
    for index, (name, value) in enumerate(cleaned.items()):
        color = CHART_COLORS[index % len(CHART_COLORS)]
        pct = value / total * 100
        sections.append(
            PieChartSection(
                value=value,
                color=color,
                radius=62,
                title=f"{pct:.0f}%",
                title_style=ft.TextStyle(size=11, weight=ft.FontWeight.W_600, color=COLORS["bg_primary"]),
                title_position=0.65,
            )
        )
        legend.append(
            ft.Row(
                [
                    ft.Container(width=10, height=10, border_radius=5, bgcolor=color),
                    ft.Text(name, size=12, expand=True),
                    ft.Text(f"{_fmt(value)} · {pct:.0f}%", size=12, color=TEXT_SECONDARY),
                ],
                spacing=8,
            )
        )

    return ft.Column(
        [
            ft.Container(
                content=PieChart(
                    sections=sections,
                    center_space_radius=26,
                    center_space_color=SURFACE,
                    sections_space=2,
                    start_degree_offset=-90,
                    width=140,
                    height=140,
                ),
                alignment=ft.Alignment.CENTER,
                padding=ft.Padding.symmetric(vertical=6),
            ),
            ft.Column(legend, spacing=8, tight=True),
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=4,
        height=height,
    )
