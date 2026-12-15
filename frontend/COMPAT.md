# Flet 1.1 compatibility notes

Workarounds and API constraints for the pinned Flet version (`1.1.4`, Python
3.14 / Pyodide `314.0.7`). Keep this list in sync whenever a workaround is added
or removed.

## 1. SegmentedButton.selected must be a list (not a set)
`ft.SegmentedButton(selected={"7"})` (a Python set) is silently accepted by the
constructor even though the field is typed `list[str]`, but msgpack cannot
serialize a set → the whole session crashes. Always pass a list:
`selected=[str(period_days)]`.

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

## 6. Pyodide publish requirements and threading model
- `flet publish` installs the CLI's exact Flet version and aborts if
  `requirements.txt` excludes it, so `scripts/github-pages-build.sh` pins
  `flet==1.1.4` and passes `--python-version 3.14` (Pyodide `314.0.7`, stable
  CPython 3.14 line rather than prerelease 3.15).
- Pyodide `314.0.7` ships `matplotlib 3.10.8` / `numpy 2.4.6`, so the Pyodide
  requirements keep `matplotlib>=3.9,<4.0` instead of the newer native floor in
  `pyproject.toml` (`>=3.11.2,<4.0`).
- Sync event handlers run on the app's single event loop in Flet 1.x. Screen
  loads keep using `load_screen()` / `page.run_task()` + `asyncio.to_thread()`.
  On desktop/server this uses worker threads; on Pyodide `WebLoop.run_in_executor`
  runs the callable inline on the single browser thread without raising.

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
