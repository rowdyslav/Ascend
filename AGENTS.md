# ASCEND

Russian Flet PWA: Today, Workouts, Nutrition, Protocol, Analytics. No auth; one default user; MongoDB. Global rules apply; project pins/invariants win.

## Stack and map
- Python **3.14.11**: `.python-version`, `requires-python >=3.14.11,<3.15`, `python:3.14.11-slim`, Actions. No 3.15/prerelease Pyodide: Vercel supports 3.12–3.14; Pyodide uses 3.14; Beanie 2.x requires `<3.14`.
- Backend: FastAPI 0.168.1, Uvicorn 0.57.0, Beanie 1.30.0, Motor 3.7.1, PyMongo 4.20.3, Pydantic 2.14.4, pydantic-settings 2.16.4, MongoDB 7.
- Frontend: Flet 1.1.4, async **Uplink 0.10.0 Consumer + AiohttpClient**, aiohttp 3.14.5, Pydantic 2.14.4, matplotlib 3.11.2. HTTPX 0.29.0 is Flet-transitive; no override.
- Independent backend/frontend uv projects with pyproject/locks; no root workspace or Node.js.
- Backend `main.py`: FastAPI/CORS/`X-Request-ID`; lifespan init/close DB, default user, seed. Models/DTO/routes/services in their directories; register routers in `api/routes/__init__.py:ROUTERS`.
- Frontend `main.py`: theme, one ApiClient, tabs, `page.on_close = lambda _: page.run_task(api.close)`. `api_routes.py`: 35 routes + handlers; `api_types.py`: APIModel/ApiError; `api_client.py`: async facade; screens/components/utils separated.
- Docker: uv image `ghcr.io/astral-sh/uv:latest`; cache `/root/.cache/uv`; `uv sync --frozen --no-install-project` before `COPY app`; strict `.dockerignore`. Compose: mongo/api/frontend, `mongo_data`, no bind mounts. Watch: backend app `sync+restart`; frontend app `sync` + Flet `--recursive`; assets `sync+restart`; manifests/locks/Dockerfiles `rebuild`.

## Run
Use `--python 3.14.11` in each subproject.

```bash
docker compose up --build
docker compose up --watch
docker compose up -d --build && docker compose watch
docker compose config --quiet

cd backend
uv sync --frozen --python 3.14.11
uv run --python 3.14.11 --frozen uvicorn app.main:app --reload --port 8000

cd ../frontend
uv sync --frozen --python 3.14.11
ASCEND_API_URL=http://localhost:8000 PYTHONPATH=. uv run --python 3.14.11 --frozen flet run --web --port 8550 app/main.py
```

Frontend `:8550`; docs `:8000/docs`; health `:8000/health`. Inline env is POSIX/Git Bash. Backend needs MongoDB; default frontend API is production.

Env: `MONGODB_URI=mongodb://localhost:27017`, `MONGODB_DB=ascend`, `DEFAULT_USER_ID=64b000000000000000000001` (ObjectId), `ASCEND_API_URL=https://backend-five-swart-37.vercel.app`. Backend reads `.env`; frontend process env only. Never commit secrets.

Seed only empty collections: 20 foods + water, 8 protocol items, 6 exercises, 3 Push/Pull/Legs workouts, 1 test/10 markers. No migrations. Reset: `docker compose down -v && docker compose up --build` (**deletes `mongo_data`**).

## Build/deploy
- **Pages temporarily unsupported** (publish lacks `uplink[aiohttp]`); use native/Docker, no Pages redeploy.
- Build: `cd frontend && uv sync --frozen --python 3.14.11 && ./build.sh` → ignored `dist/`. Keep `github-pages-build.sh`: clean/copy app+assets, entry shim + `app.tar.gz`, generated Pyodide requirements (legacy exception), `flet publish` with `BASE_URL=/Ascend/` + hash routes. Direct `app/main.py` publishing breaks imports. Keep stable Pyodide and wider matplotlib range.
- `deploy-pages.yml`: main/manual, Python 3.14.11 + uv, frozen frontend sync, build/publish; Pages Source = Actions.
- Icons only on logo change: `cd frontend && uv run --python 3.14.11 --frozen python scripts/make_icons.py`.
- Vercel: root `backend`, ASGI `app.main:app`, dashboard Python 3.14 (platform patch), three backend env vars. `cd backend && vercel`, then `vercel --prod`; no `vercel.json`.

## Code rules
- Exact annotations; retain `from app.*`; no unit tests, custom `.pyi`, type-checker ignores or unnecessary packages.
- Ruff: `py314`, line-length 120. Backend groups: `A,ANN,ARG,ASYNC,B,C4,E4,E7,E9,F,FAST,FLY,FURB,G,I,ISC,LOG,N,PERF,PIE,PLC,PLE,PLR,PLW,PTH,RET,RUF,SIM,T20,UP,W,YTT`; ignore `E501`. Frontend: `select=["ALL"]`; only approved ignores in `frontend/pyproject.toml`.
- Pyright both: `standard`, `pythonVersion=3.14`, `useLibraryCodeForTypes=true`. `none`: `reportMissingTypeStubs`, `reportUnknownMemberType/ArgumentType/VariableType/ParameterType`, `reportUntypedBaseClass/FunctionDecorator/ClassDecorator`. `error`: `reportIncompatibleMethodOverride/VariableOverride`, `reportGeneralTypeIssues`, `reportReturnType`, `reportOptionalMemberAccess/Subscript`, `reportPrivateImportUsage`, `reportUnusedImport/Variable`, `reportUnnecessaryTypeIgnoreComment`. Keep venv/import resolution from pyproject.
- Backend: async endpoints; FastAPI Query/dependencies via `Annotated`; Beanie via `operator.eq/ne`, never `not Model.field`. Export Documents/add to `ALL_MODELS`; embedded Nutrients unregistered. Indexes in Settings; no migrations. DTO `extra=forbid`, Field constraints; `dto()` maps `_id`→`id`; `object_id`/`get_document` give 422/404. Day writes call `refresh_completion`; availability only `item_is_due`.
- Beanie encoder stores `datetime.time` as `HH:MM:SS`; upgrades require time/aware-UTC round-trip checks. Sync nutrition goals in backend config/frontend constants; UI uses `goals_for(rest/refeed)`.
- Preserve: nutrients `per_100g*weight_g/100`; tonnage `weight_kg*reps` excluding warmup; Epley 1RM `weight_kg*(1+reps/30)`; weighted protocol/workout/nutrition/checks; duplicate dose within ±5 min →409 unless `force_duplicate`; stock decreases only for `taken` with matching unit; injection rotation picks oldest-used zone; marker low/high/normal or None.
- Frontend: screen `(page,api,navigate)->ft.Control`; `SCREENS`=`TABS` order; navigate(index). API only awaited ApiClient via `page.run_task`/`load_screen`; no `asyncio.to_thread`/direct HTTP. Keep loading overlay, shared UI, Russian texts, closure state, draw/navigate, memory-only favorites/recipes. matplotlib Agg, closed figures, base64 PNG. Record workarounds in `COMPAT.md`.
- Flet: selected=list, not set; border radius by keyword; no expand in wrap Row or None in controls; CDN sets canvasKit/fontFallback base URLs null.

## Checks and data
No tests/pytest/backend CI; never claim they ran.

```bash
cd backend
uvx ruff check app && uvx ruff format --check app && uvx pyright
uv run --python 3.14.11 --frozen python -m compileall -q app
cd ../frontend
uv run --python 3.14.11 --frozen ruff check app
uv run --python 3.14.11 --frozen ruff format --check app
uv run --python 3.14.11 --frozen pyright
uv run --python 3.14.11 --frozen uv pip check
uv run --python 3.14.11 --frozen python -m compileall -q app scripts
cd .. && sh -n frontend/build.sh frontend/scripts/github-pages-build.sh
docker compose config --quiet
```

Functional: Docker; health/docs/today + MongoDB/seed; `:8550`; affected API/UI, loading, network failure/redraw. Skip static build.

Open CORS/public medical data. Auth/multiuser requires ownership checks for nested IDs. Keep `X-Request-ID`, error logs, non-crashing `ApiError`.
