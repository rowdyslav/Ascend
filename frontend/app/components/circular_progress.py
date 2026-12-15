import flet as ft
from flet_charts import PieChart, PieChartSection

from app.theme import ACCENT, COLORS, GRADIENTS, SURFACE, TEXT


def _ring_sections(pct: float, radius: float) -> list[PieChartSection]:
    sections: list[PieChartSection] = []
    if pct > 0:
        sections.append(PieChartSection(value=pct, radius=radius, gradient=GRADIENTS["circular"]))
    if pct < 1:
        sections.append(PieChartSection(value=1.0 - pct, radius=radius, color=COLORS["progress_bg"]))
    return sections


class CircularProgress(ft.Stack):
    """Progress ring: native flet-charts gradient donut or plain ft.ProgressRing."""

    def __init__(
        self, value: float, size: int = 92, stroke: int = 9, gradient: bool = False, label: str | None = None
    ) -> None:
        self.value_pct = max(0.0, min(float(value), 100.0))
        self.size = size
        self.stroke = stroke
        self.gradient = gradient
        self.custom_label = label
        self.ring: ft.ProgressRing | None = None
        self.pie: PieChart | None = None
        self.label = ft.Text(self._label_text(), size=20 if gradient else 18, weight=ft.FontWeight.BOLD, color=TEXT)
        if gradient:
            self.pie = PieChart(
                sections=_ring_sections(self.value_pct / 100.0, size / 2),
                center_space_radius=max(size / 2 - stroke, 0),
                center_space_color="transparent",
                sections_space=0,
                start_degree_offset=-90,
                width=size,
                height=size,
            )
            indicator: ft.Control = self.pie
        else:
            self.ring = ft.ProgressRing(
                value=self.value_pct / 100, width=size, height=size, stroke_width=stroke, color=ACCENT, bgcolor=SURFACE
            )
            indicator = self.ring
        super().__init__(
            [indicator, ft.Container(content=self.label, width=size, height=size, alignment=ft.Alignment.CENTER)],
            width=size,
            height=size,
        )

    def _label_text(self) -> str:
        return self.custom_label if self.custom_label is not None else f"{round(self.value_pct)}%"

    def set_value(self, value: float) -> None:
        self.value_pct = max(0.0, min(float(value), 100.0))
        self.label.value = self._label_text()
        if self.pie is not None:
            self.pie.sections = _ring_sections(self.value_pct / 100.0, self.size / 2)
            self.pie.update()
        elif self.ring is not None:
            self.ring.value = self.value_pct / 100
            self.ring.update()
        self.label.update()
