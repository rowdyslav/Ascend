import base64
import io
from collections.abc import Iterable

import flet as ft
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from app.theme import ACCENT, MUTED, PURPLE, SUCCESS, SURFACE, TEXT, TEXT_SECONDARY, WARNING

CHART_COLORS = [ACCENT, PURPLE, WARNING, SUCCESS]

# В bundled .pyi matplotlib 3.11 у методов Axes/Figure объявлены неаннотированные **kwargs,
# поэтому Pyright strict помечает их тип как частично неизвестный (reportUnknownMemberType).


def _image(buffer: io.BytesIO, height: int) -> ft.Image:
    data_uri = "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()
    return ft.Image(src=data_uri, height=height, fit=ft.BoxFit.CONTAIN)


def _new_figure(size: tuple[float, float]) -> tuple[Figure, Axes]:
    """Matplotlib figure/axis with the shared dark styling applied."""
    figure, axis = plt.subplots(figsize=size, dpi=120)
    figure.patch.set_facecolor(SURFACE)
    axis.set_facecolor(SURFACE)
    axis.tick_params(colors=TEXT_SECONDARY, labelsize=8)  # pyright: ignore[reportUnknownMemberType]
    for spine in axis.spines.values():
        spine.set_color(MUTED)
    return figure, axis


def _to_png(figure: Figure) -> io.BytesIO:
    figure.tight_layout()  # pyright: ignore[reportUnknownMemberType]
    buffer = io.BytesIO()
    figure.savefig(buffer, format="png", facecolor=figure.get_facecolor())  # pyright: ignore[reportUnknownMemberType]
    plt.close(figure)
    return buffer


def line_chart(series: dict[str, Iterable[float]], labels: list[str], height: int = 210) -> ft.Image:
    figure, axis = _new_figure((6, 2.3))
    for (name, values), color in zip(series.items(), CHART_COLORS, strict=False):
        axis.plot(range(len(labels)), list(values), label=name, color=color, linewidth=2)  # pyright: ignore[reportUnknownMemberType]
    axis.set_xticks(range(len(labels)))  # pyright: ignore[reportUnknownMemberType]
    axis.set_xticklabels(labels, rotation=30, ha="right")  # pyright: ignore[reportUnknownMemberType]
    legend = axis.legend(frameon=False, fontsize=8)  # pyright: ignore[reportUnknownMemberType]
    for text in legend.get_texts():
        text.set_color(TEXT)
    return _image(_to_png(figure), height)


def pie_chart(values: dict[str, float], height: int = 220) -> ft.Image:
    figure, axis = _new_figure((4, 2.5))
    cleaned: dict[str, float] = {name: max(value, 0.0) for name, value in values.items()}
    if sum(cleaned.values()) == 0:
        cleaned = {"Нет данных": 1.0}
    axis.pie(
        list(cleaned.values()),
        labels=list(cleaned.keys()),
        autopct="%1.0f%%",
        colors=CHART_COLORS,
        textprops={"color": TEXT, "fontsize": 9},
    )
    return _image(_to_png(figure), height)
