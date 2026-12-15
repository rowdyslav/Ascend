# Flet 1.1 compatibility notes

Workarounds and API constraints for the pinned Flet version (`1.1.4`, Python
3.14 / Pyodide `314.0.7`). Keep this list in sync whenever a workaround is added
or removed.

## 1. SegmentedButton.selected must be a list (not a set)
`ft.SegmentedButton(selected={"7"})` (a Python set) is silently accepted by the
constructor even though the field is typed `list[str]`, but msgpack cannot
serialize a set → the whole session crashes. Always pass a list:
`selected=[str(period_days)]`. Multi-select (protocol weekdays) uses
`allow_multiple_selection=True` together with `allow_empty_selection=True`
(empty selection means "every day").

## 2. RoundedRectangleBorder radius must be a keyword argument
`side` is the first dataclass field of `ft.RoundedRectangleBorder`, so
`ft.RoundedRectangleBorder(12)` binds `side=12` instead of `radius=12` and
breaks button layout on the web client. Use `ft.RoundedRectangleBorder(radius=12)`.

## 3. `expand` child inside `Row(wrap=True)` greys out the whole page
`Row(wrap=True)` maps to Flutter's `Wrap`, which measures children with
unbounded main-axis constraints. An `expand=True` child (e.g. a full-width
`Dropdown`) cannot be laid out there and paints a full-viewport grey slab. Keep
`expand` children in their own non-wrap row and use fixed widths inside wrap rows.

## 4. Form field borders use `OutlineInputBorder` per state
`TextField`/`Dropdown` properties `border_color`, `focused_border_color`,
`border_radius`, `border_width` and `focused_border_width` are deprecated since
Flet 1.0 (scheduled for removal in 1.3.0). `AppTextField` passes
`border={ft.ControlState.DEFAULT: ft.OutlineInputBorder(...), ft.ControlState.FOCUSED: ft.OutlineInputBorder(...)}`
with explicit widths (`1` default, `2` focused) to preserve the pre-1.0 look.

## 5. Page.meta removed; PWA metadata lives in assets/index.html
`ft.Page` no longer exposes `page.meta`. Static iOS PWA meta tags live in
`frontend/assets/index.html`; `flet publish` rewrites `<title>`, description and
`apple-mobile-web-app-title` from CLI options.

## 6. Async API layer, loading model and submit guard
- The API client is strictly asynchronous: `uplink==0.10.0` with the
  `aiohttp==3.14.5` backend (`AiohttpClient`). All screen loads and API calls
  run on the Flet event loop via `page.run_task(...)`; never use direct HTTP or
  `asyncio.to_thread()`.
- `load_screen()` awaits an async `build_fn`. On the first load (empty root) it
  pushes a full-screen `LoadingOverlay`; on repeat loads (date/period/tab
  switches) it renders an inline `ft.Shimmer` skeleton (`skeleton_screen()`)
  instead of a scrim. Errors render `error_state()` with a «Повторить» button,
  and the overlay is always removed in `finally`.
- `submit_task(page, button, action)` in `components/buttons.py` disables the
  submit button for the duration of the awaited action and re-enables it in
  `finally` (with a detached-control-safe update) to prevent double POSTs.
- `ApiError` carries `status` and `detail` parsed from the FastAPI error body;
  duplicate dose confirmation checks `exc.status == 409`, not message text.
- `_map_client_error` logs the raw `aiohttp` exception via `logger.warning` and
  raises a short Russian `ApiError` («Таймаут соединения…», «Нет соединения с
  сервером…», «Ошибка соединения…») so users never see `ssl:default [Name or
  service not known]` noise.

## 7. CDN builds require null canvasKitBaseUrl and fontFallbackBaseUrl
In Flet 1.1.4 `patch_index.py` only overrides `canvasKitBaseUrl` and
`fontFallbackBaseUrl` when `--no-cdn` is passed. Hardcoded paths such as
`"/canvaskit/"` or `"assets/fonts/"` in `assets/index.html` are left untouched
in default CDN builds and cause 404s plus an infinite loading spinner. Both
values must stay `null` in `assets/index.html`.

## 8. Never put None inside controls lists
A `None` entry in `Row`/`Column`/`Stack` controls (e.g.
`ft.Icon(...) if icon else None`) renders as a grey rectangle over the content
in Flet 1.1.4. Omit optional children with conditional unpacking
(`*([control] if condition else [])`) or filter `None` out of the list.

## 9. Uplink + aiohttp and Pyodide / GitHub Pages status
- The API layer uses declarative `uplink==0.10.0` with the async `aiohttp`
  backend (`app/api_routes.py`, `app/api_client.py`, `app/api_types.py`).
  Pydantic v2 models are used for responses via `@returns.json()`; request
  bodies are plain dicts sent with `@json` + `Body`. No `httpx` override is
  needed (`httpx` is Flet-transitive only).
- **Uplink + Python 3.14 `TypeAliasType`:** when `@post`/`@put`/`@patch` uses
  `args={"payload": Body}` without an explicit type, Uplink copies the
  parameter annotation (`Mapping[str, JsonValue]`) into `Body.type`. Its
  `DictConverter` then calls `JsonValue(...)` per value, which raises
  `TypeError: 'typing.TypeAliasType' object is not callable` on Python 3.14.
  Every body argument in `api_routes.py` therefore uses `Body(dict)` so
  Uplink passes the mapping through unchanged while the Python signature
  keeps `Mapping[str, JsonValue]`. Do not use `@returns.json()` on
  `dict[str, JsonValue]` for the same reason.
- **Uplink `AiohttpClient` error bodies:** `@response_handler` receives a
  `ThreadedResponse` (after Uplink has already awaited `response.text()`), so
  `response.text` is a callable `ThreadedCoroutine`, not a `str`. `_raise_for_status`
  calls `raw_text()` when `callable(raw_text)` before parsing the JSON `detail`;
  passing the attribute straight to `json.loads` raised `TypeError` on every
  non-2xx response.
- **Static Pyodide / GitHub Pages temporarily incompatible:** the generated
  Pyodide `requirements.txt` in `scripts/github-pages-build.sh` does not yet
  include `uplink[aiohttp]`. The GitHub Pages static bundle remains unsupported
  until the deploy pipeline is updated; native and Docker frontends
  (`flet run --web`) are the supported targets.

## 10. Charts use `flet-charts==1.1.4` (not core `ft`, not matplotlib)
- In Flet 1.1.4 `LineChart`, `BarChart` and `PieChart` were moved out of core
  `flet` into the official `flet-charts` extension (pinned to the exact Flet
  version: `flet-charts==1.1.4` requires `flet==1.1.4`). Import chart classes
  from `flet_charts`.
- `LineChart` takes `min_x`/`max_x` explicitly (`0`..`len(labels) - 1`, with
  `max_x >= 1` for a single point). `BarChart` has **no** `min_x`/`max_x`
  parameters — its X range is derived from `BarChartGroup.x`.
- **Custom `ChartAxisLabel`s require `ChartAxis.label_spacing`:** without an
  explicit `interval`, `fl_chart` auto-computes a pixel-based step and calls
  `getTitlesWidget` at values that do not match the custom labels, leaving only
  `show_min`/`show_max`. `charts.py` sets `label_spacing=step` and places ticks
  at `min + step * i` (plus `max` via `show_max=True`); the Dart side matches
  labels within `epsilon = meta.appliedInterval * 1e-3`
  (`sdk/python/packages/flet-charts/src/flutter/flet_charts/lib/src/utils/charts.dart`).
  X ticks sample at most ~5 labels so they never overlap on narrow screens.
  Top/right axes are explicitly set to `ChartAxis(show_labels=False)`.
- `PieChartSection` has no `tooltip` field (and `badge` is listed in
  `skip_properties`), so `pie_chart()` renders exact values and percentages in
  a legend below a centered, padded donut plus `%` titles on slices (fits
  360 px viewports without touching card edges).
- `CircularProgress(gradient=True)` is a native two-section `PieChart` donut
  using `GRADIENTS["circular"]` (a `SweepGradient`); `ft.ProgressRing` has no
  `gradient` parameter in 1.1.4.
- `matplotlib` is no longer imported anywhere in `app/`. It stays in
  `pyproject.toml` only because the manual PWA icon generator
  `scripts/make_icons.py` still uses its Agg backend.

## 11. Shimmer, DatePicker/TimePicker and AnimatedSwitcher
- `ft.Shimmer` requires either `gradient` or **both** `base_color` and
  `highlight_color`, otherwise its validation rule raises `ValueError`.
  There is no `ft.Skeleton` control in Flet 1.1.4.
- `ft.TimePicker` is a `DialogControl` shown with `page.show_dialog(...)`;
  `on_change` fires on confirm with `e.control.value: time`. Shared helpers
  live in `components/inputs.py` (`pick_date`, `pick_time`).
- **Do not use `ft.DatePicker` for calendar dates (browser TZ is lost):** Flet's
  Dart `FletMsgpackEncoder` serializes every `DateTime` via `object.toUtc()`
  for both `DatePicker.value` and `ControlEvent.data`. Flet 1.1.4 exposes no
  browser timezone offset or JS-eval API (`Page._invokeMethod` only supports
  `take_screenshot`, `take_animation`, `push_route`, `get_device_info`,
  `get_package_info`, `set_allowed_device_orientations`; `WebDeviceInfo` and
  `PageMediaData` have no timezone). Neither `.date()` nor
  `.astimezone().date()` on the Python side can recover the picked day when
  the server/container TZ differs from the browser TZ (e.g. Docker UTC vs
  browser UTC+3 turns Dec 16 into Dec 15). All date selection therefore goes
  through `components/inputs.py:pick_date()`, a Day/Month/Year `AlertDialog`
  (with Russian month names from `MONTHS_RU` and `last_date` validation) that
  builds `date(year, month, day)` directly without any timezone conversion.
- **`SnackBar` shares the dialog stack:** `show_snack()` calls
  `page.show_dialog(ft.SnackBar(...))`, pushing onto `page._dialogs`. Calling
  `show_snack()` *before* `page.pop_dialog()` makes `pop_dialog()` dismiss the
  SnackBar and leaves the form dialog open. Always `page.pop_dialog()` first,
  then `show_snack(...)`.
- `main.py` wraps the active screen in `ft.AnimatedSwitcher` (180 ms fade).
  Each tab container is keyed `tab-{index}` and a fresh `body` container is
  created on tab change: reusing one control instance across the outgoing and
  incoming switcher children would register the same control ID twice during
  the transition. Same-tab `navigate(index)` updates `body.content` in place
  (no fade flicker, still a full screen reload).

## 12. Backend contracts relied upon by the UI
- **`POST /body-metrics` overwrites every field:** the backend iterates
  `payload.model_dump()` (without `exclude_unset`) and assigns `None` to any
  omitted optional metric. `today.py:_metric_payload()` therefore sends all
  existing `BodyMetric` fields merged with the edited key (never a default
  weight). After metric/dose writes, `today.py` refetches `get_day_today()` to
  refresh the `CircularProgress` ring and `uncompleted` from the backend's
  `refresh_completion()`.
