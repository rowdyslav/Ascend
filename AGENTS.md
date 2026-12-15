# ASCEND

Russian Flet PWA: Today, Workouts, Nutrition, Protocol, Analytics. One default user, no auth; MongoDB storage.

## Stack
- Python **3.14.11** in both `.python-version`, `requires-python >=3.14.11,<3.15`, Docker and Actions. Keep 3.14: Vercel supports 3.12–3.14; stable Pyodide uses 3.14; Beanie 2.x requires `<3.14`.
- Backend: FastAPI 0.168.1, Uvicorn 0.57.0, Beanie 1.30.0, Motor 3.7.1, PyMongo 4.20.3, Pydantic 2.14.4, pydantic-settings 2.16.4, MongoDB 7.
- Frontend: Flet 1.1.4, async Uplink 0.10.0 Consumer + AiohttpClient/aiohttp 3.14.5, Pydantic 2.14.4, `flet-charts` 1.1.4. HTTPX 0.29.0 is Flet-transitive. matplotlib 3.11.2 only for `scripts/make_icons.py`, never app charts.
- Independent backend/frontend uv projects with committed locks; no root workspace/Node.js. Keep Ruff/Pyright configs in their pyprojects; no ignores/custom stubs.

## Layout
- `backend/app/main.py`: FastAPI/CORS/`X-Request-ID`, DB lifespan/default user/seed. `core/`: config, Motor/Beanie, UTC/time encoding. `models/`: Documents + `ALL_MODELS`. `schemas/`: DTO. `api/routes/`: endpoints; register in `ROUTERS`. `services/`: domain calculations.
- `frontend/app/main.py`: theme, one ApiClient, tabs, `page.on_close` closes aiohttp. `api_routes.py`: 35 Uplink routes + handlers. `api_types.py`: Pydantic models/ApiError. `api_client.py`: async facade. `screens/`: five screens. `components/`: shared UI, native charts, async controls. `utils/`: loading/constants. Keep this structure; no new architecture layers.
- API calls: awaited ApiClient via `page.run_task`/`load_screen`, never `asyncio.to_thread`/direct HTTP. Russian UI; loading/retry/error feedback. Follow all workarounds in `frontend/COMPAT.md` (charts `label_spacing`, date-only `pick_date`, dialog/snackbar order, controls/list rules).

## Commands
Use `--python 3.14.11` in each subproject.

```bash
docker compose up --build                 # images
docker compose up --watch                 # development sync
docker compose config --quiet

cd backend
uv sync --frozen --python 3.14.11
uv run --python 3.14.11 --frozen uvicorn app.main:app --reload --port 8000
uvx ruff check app && uvx ruff format --check app && uvx pyright
uv run --python 3.14.11 --frozen python -m compileall -q app

cd ../frontend
uv sync --frozen --python 3.14.11
ASCEND_API_URL=http://localhost:8000 PYTHONPATH=. uv run --python 3.14.11 --frozen flet run --web --port 8550 app/main.py
uv run --python 3.14.11 --frozen ruff check app
uv run --python 3.14.11 --frozen ruff format --check app
uv run --python 3.14.11 --frozen pyright
uv run --python 3.14.11 --frozen uv pip check
uv run --python 3.14.11 --frozen python -m compileall -q app scripts
```

Ports: frontend 8550, API/docs 8000. Env: `MONGODB_URI=mongodb://localhost:27017`, `MONGODB_DB=ascend`, `DEFAULT_USER_ID=64b000000000000000000001`, `ASCEND_API_URL=https://backend-five-swart-37.vercel.app`. Backend reads `.env`; frontend process env. Never commit secrets.

Full reset (deletes MongoDB volume): `docker compose down -v && docker compose up --build`.

## Build/deploy
- GitHub Pages temporarily unsupported until publish dependencies include Uplink and flet-charts. Existing build: `cd frontend && uv sync --frozen --python 3.14.11 && ./build.sh`; preserve `scripts/github-pages-build.sh` package shim/`app.tar.gz`, stable Pyodide and `BASE_URL=/Ascend/` hash routing. Do not publish `app/main.py` directly.
- Icons only after logo change: `cd frontend && uv run --python 3.14.11 --frozen python scripts/make_icons.py`.
- Vercel: root `backend`, ASGI `app.main:app`, dashboard Python 3.14, required backend env vars. `cd backend && vercel`, then `vercel --prod`.
