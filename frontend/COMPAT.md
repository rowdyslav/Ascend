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

## 6. Async API layer and loading model
- The API client is strictly asynchronous: `uplink==0.10.0` with the
  `aiohttp==3.14.5` backend (`AiohttpClient`). All screen loads and API calls
  run on the Flet event loop via `page.run_task(...)`; the old
  `asyncio.to_thread()` workaround for a synchronous `httpx`/`Sensei` client is
  removed.
- `load_screen()` now expects an async `build_fn` and awaits it directly while
  keeping the loading overlay on the UI thread.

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
  bodies are plain dicts sent with `@json` + `Body`.
- `uv sync` and `uv pip check` are clean: the Sensei/HTTPX 0.27.2 override is
  removed, and the direct `httpx` dependency is gone. Flet's own `httpx>=0.28.1`
  native dependency is still satisfied by its own metadata.
- **Static Pyodide / GitHub Pages temporarily incompatible:** the generated
  Pyodide `requirements.txt` in `scripts/github-pages-build.sh` does not yet
  include `uplink[aiohttp]`. The GitHub Pages static bundle remains unsupported
  until the deploy pipeline is updated; native and Docker frontends
  (`flet run --web`) are the supported targets.
