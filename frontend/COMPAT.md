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

## 9. Sensei 0.1.1.post3 + HTTPX 0.27.2 override (and temporary GitHub Pages incompatibility)
The API layer uses declarative `sensei==0.1.1.post3` (`app/api_routes.py`,
`app/api_client.py`, `app/api_types.py`) over synchronous `httpx>=0.27.2,<0.28.0`
(resolved to `httpx==0.27.2`).

- **`[tool.uv] override-dependencies` and runtime compatibility:** `flet==1.1.4`
  declares `httpx>=0.28.1` on native platforms (`platform_system != "Emscripten"`),
  while `sensei==0.1.1.post3` pins `httpx>=0.27.2,<0.28.0`. The uv override keeps
  `httpx 0.27.2` so both packages install together. Runtime is compatible: Flet
  imports `httpx` only inside `flet/auth` (basic `AsyncClient` requests/responses
  unchanged in 0.27.2), `flet_cli` does not use `httpx`, and the only breaking
  change in `httpx 0.28` (removal of the deprecated `proxies=` argument) is not
  used. `uv sync --frozen` and live Flet/Sensei checks pass.
- **`uv pip check` metadata mismatch:** `uv pip check` still reports that `flet
  1.1.4` requires `httpx>=0.28.1` while `sensei 0.1.1.post3` requires
  `httpx<0.28.0`. This is expected with the override; do not "fix" it by removing
  the override or downgrading Sensei back to bare `httpx`. Remove the shortcut
  once upstream Sensei supports `httpx>=0.28` (or via a maintained fork).
- **Upstream Sensei workarounds:** `app/sensei_adapter.py` isolates subclasses
  addressing missing `py.typed`, Pydantic 2.14 normalization of
  `Query(alias=...)`/`Body(embed=False)`, crashes on JSON list responses,
  recursive stripping of explicit JSON `null`, dropped empty `{}` POST bodies,
  and HTTP/non-JSON error mapping to `ApiError` (since `raise_for_status` runs
  before `finalize`).
- **Static Pyodide / GitHub Pages temporarily incompatible:**
  `scripts/github-pages-build.sh` still writes `httpx>=0.28.1,<1.0` and omits
  `sensei` in the generated Pyodide `requirements.txt` (Pyodide 314.0.7 ships
  `httpx 0.28.1`, conflicting with `sensei`'s `httpx<0.28.0`). The GitHub Pages
  static bundle is temporarily unsupported until the deploy pipeline is updated;
  native and Docker frontends (`flet run --web`) are the supported targets.
