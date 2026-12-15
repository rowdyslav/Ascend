# ASCEND — MVP

Мобильный трекер здоровья, тренировок и протокола. Бэкенд — FastAPI + MongoDB (Beanie),
фронтенд — Flet. Без авторизации: один пользователь по умолчанию, создаётся при первом старте.

- Фронтенд: https://rowdyslav.github.io/Ascend/ — **временно не поддерживается**: publish-зависимости статической сборки GitHub Pages/Pyodide ещё не содержат Uplink и flet-charts; поддерживаемые режимы запуска сейчас — **native и Docker** (передеплой Pages будет выполнен позже)
- Бэкенд: https://backend-five-swart-37.vercel.app (Swagger: `/docs`)

## Стек

- Python 3.14.11 (CPython), менеджер зависимостей [uv](https://docs.astral.sh/uv/) (локфайлы `uv.lock` закоммичены, версия закреплена в `.python-version`)
- Backend: FastAPI 0.168.1 + Uvicorn 0.57.0, MongoDB 7 + Beanie 1.30.0 (Motor 3.7.1, PyMongo 4.20.3), Pydantic 2.14.4 + pydantic-settings 2.16.4
- Frontend: Flet 1.1.4, нативные интерактивные графики flet-charts 1.1.4 (Line/Bar/Pie и gradient donut), строго асинхронный декларативный клиент Uplink 0.10.0 (`Consumer` + `AiohttpClient`, aiohttp 3.14.5), Pydantic 2.14.4 для моделей API; matplotlib 3.11.2 — только для генерации PWA-иконок (`scripts/make_icons.py`)
- Качество кода: Ruff и Pyright (`standard` с `useLibraryCodeForTypes = true`, 0 ошибок) — в backend запускаются изолированно через `uvx`, во frontend установлены в dev-группе (`ruff>=0.17.7` с `select = ["ALL"]`, `pyright>=1.1.414`)
- Docker Compose: `api` (:8000), `frontend` (:8550), `mongo` (:27017); образы на `python:3.14.11-slim` + `ghcr.io/astral-sh/uv:latest` с cache mounts и отдельным слоем зависимостей до копирования кода

Версии зависимостей выше — минимальные/проверенные для текущего стека. CPython 3.15.3
не используется: Vercel официально поддерживает Python 3.12–3.14, стабильный Flet/Pyodide
исполняет браузерный код на Python 3.14, а Beanie 2.x требует Python `<3.14`.
HTTPX 0.29.0 во frontend присутствует только как транзитивная зависимость Flet,
`[tool.uv] override-dependencies` не используется, `uv sync` и `uv pip check` проходят чисто.

## Запуск (Docker Compose)

Обычный запуск из собранного образа (bind mounts не используются):

```bash
docker compose up --build
```

Разработка с Compose Watch (автосинхронизация изменений в контейнеры):

```bash
docker compose up --watch
# либо: docker compose up -d --build && docker compose watch
```

Что отслеживает Watch:

- `backend/app` — `sync+restart` в `/app/app`;
- `frontend/app` — `sync` в `/app/app` (Flet запущен с `--recursive` и перезагружает экраны);
- `frontend/assets` — `sync+restart` в `/app/assets`;
- `pyproject.toml`, `uv.lock`, `Dockerfile` — `rebuild` соответствующего образа.

После старта:

- Фронтенд: http://localhost:8550
- API и Swagger: http://localhost:8000/docs
- Healthcheck: http://localhost:8000/health

## Запуск без Docker (разработка)

Бэкенд (нужен MongoDB на localhost:27017):

```bash
cd backend
uv sync --frozen --python 3.14.11
uv run --python 3.14.11 --frozen uvicorn app.main:app --reload --port 8000
```

Фронтенд:

```bash
cd frontend
uv sync --frozen --python 3.14.11
ASCEND_API_URL=http://localhost:8000 PYTHONPATH=. uv run --python 3.14.11 --frozen flet run --web --port 8550 app/main.py
```

Команды с inline-переменными рассчитаны на POSIX shell/Git Bash. Версия `3.14.11` уже
закреплена в `.python-version` каждого подпроекта, флаг `--python 3.14.11` выбирает её явно.
`ASCEND_API_URL` можно не задавать — тогда фронт будет ходить в прод-бэкенд
(`https://backend-five-swart-37.vercel.app`).

## Проверка кода (Ruff и Pyright)

В обоих подпроектах настроены Ruff и Pyright (`typeCheckingMode = "standard"`, `useLibraryCodeForTypes = true`), текущее состояние — 0 ошибок. Внешние missing stubs / unknown / untyped diagnostics отключены, проверки целостности нашего кода переведены в `error`; `# pyright: ignore`, `# type: ignore` и собственные `.pyi`-стабы не используются. Ruff в backend использует строгие группы правил, во frontend — `select = ["ALL"]` с задокументированным `ignore`. Автоматических unit-тестов в проекте нет.

Backend (инструменты запускаются изолированно через `uvx`, без добавления в зависимости):

```bash
cd backend
uvx ruff check app
uvx ruff format --check app
uvx pyright
```

Frontend (dev-зависимости из `[dependency-groups] dev`):

```bash
cd frontend
uv sync --frozen --python 3.14.11
uv run --python 3.14.11 --frozen ruff check app
uv run --python 3.14.11 --frozen ruff format --check app
uv run --python 3.14.11 --frozen pyright
uv run --python 3.14.11 --frozen uv pip check
```

## Сид данных

Сид запускается автоматически при первом старте бэкенда, если база пуста:

- дефолтный пользователь (id задаётся `DEFAULT_USER_ID`, см. `docker-compose.yml`);
- ~20 продуктов с реальными нутриентами (творог, курица, гречка, рис, яйца, банан, овсянка и т.д.);
- 8 препаратов протокола (миноксидил местно и 2.5 мг, тадалафил, дутастерид, омега-3, магний, тестостерон по ср+вс, витамин D3);
- 6 упражнений каталога и 3 шаблонных тренировки (Push/Pull/Legs);
- 1 анализ с 10 маркерами (тестостерон, эстрадиол, ферритин, витамин D и др.).

Повторный сид не запускается: он выполняется только если коллекции пусты.
Чтобы пересоздать данные с нуля:

```bash
docker compose down -v && docker compose up --build
```

## Деплой фронтенда на GitHub Pages

> [!WARNING]
> **Временно не поддерживается.** Статическая сборка GitHub Pages/Pyodide сейчас не поддерживается:
> `frontend/scripts/github-pages-build.sh` и генерируемый publish `requirements.txt` ещё не содержат
> Uplink (`uplink[aiohttp]`) и `flet-charts`. Поддерживаемые режимы запуска фронтенда сейчас —
> **native и Docker**. Передеплой GitHub Pages будет выполнен отдельно после адаптации publish-зависимостей.

Существующий процесс сборки (будет адаптирован при передеплое): статический бандл собирается
скриптом `frontend/scripts/github-pages-build.sh`. Он стейджит пакет `app/` + `assets/`
во временную папку, генерирует entry-шим `main.py` и закреплённый `requirements.txt` для Pyodide,
затем вызывает `flet publish` с `--base-url /Ascend/` (репозиторий называется `Ascend`) и
кладёт результат в `frontend/dist/`.

Локальная сборка (нужен uv и Python 3.14.11):

```bash
cd frontend
uv sync --frozen --python 3.14.11
./build.sh            # результат — в frontend/dist/
```

В браузере приложение исполняется на стабильном Pyodide (Python 3.14) в составе
Flet 1.1.4; prerelease-версии Pyodide не используются.

Автодеплой: после push в `main` воркфлоу `.github/workflows/deploy-pages.yml`
устанавливает Python 3.14.11, синхронизирует зависимости через `uv sync --frozen`,
собирает бандл и публикует его на GitHub Pages. В настройках репозитория один раз выберите
**Settings → Pages → Source → GitHub Actions**. Адрес после деплоя:
`https://rowdyslav.github.io/Ascend/`.

## Деплой бэкенда на Vercel

Бэкенд лежит в `backend/` и деплоится как Vercel-проект (корень проекта — `backend/`).

1. Первый раз: `cd backend && vercel` (Vercel CLI) или импортируйте репозиторий
   через дашборд и укажите **Root Directory = backend**.
2. В **Settings → General → Python Version** выберите **3.14**
   (Vercel официально поддерживает Python 3.12–3.14; в dashboard выбирается
   minor-версия, а точный patch-релиз контролируется платформой).
3. В **Settings → Environment Variables** добавьте:
   - `MONGODB_URI` — строка подключения к Mongo (Atlas);
   - `MONGODB_DB` — `ascend`;
   - `DEFAULT_USER_ID` — `64b000000000000000000001`.
4. Деплой: `vercel --prod` (или push в `main`, если подключён git-деплой).

Отдельный `vercel.json` для бэкенда не нужен: Vercel сам определяет ASGI-приложение
(`app.main:app`) и за его деплой не требуется дополнительная конфигурация.


## Структура

```
ascend/
├── docker-compose.yml
├── .github/workflows/
│   └── deploy-pages.yml          # CI: сборка и деплой фронта на GitHub Pages
├── backend/
│   ├── app/
│   │   ├── main.py               # FastAPI + lifespan (init/seed)
│   │   ├── core/                 # config (pydantic-settings), db (beanie init)
│   │   ├── models/               # Beanie-модели: user, day, body_metric, workout,
│   │   │                         #   nutrition (Nutrients embedded), protocol, lab
│   │   ├── schemas/              # Pydantic DTO
│   │   ├── api/routes/           # days, body_metrics, workouts, nutrition,
│   │   │                         #   protocol, lab, analytics
│   │   └── services/             # day completion, nutrient scaling, tonnage/1RM, seed
│   ├── .python-version           # Python 3.14.11
│   ├── pyproject.toml            # зависимости + uv
│   ├── uv.lock
│   └── Dockerfile
├── frontend/
│   ├── app/
│   │   ├── main.py               # Flet entry + bottom navigation + page.on_close(api.close)
│   │   ├── theme.py              # graphite #14161A + teal #2DD4BF + purple #A78BFA
│   │   ├── api_client.py         # асинхронный фасад ApiClient поверх Uplink AiohttpClient
│   │   ├── api_routes.py         # 35 маршрутов Uplink Consumer + response/error handlers
│   │   ├── api_types.py          # Pydantic v2 модели APIModel и ApiError
│   │   ├── components/           # charts (flet-charts), inputs (pick_date), loading (Shimmer), sheets
│   │   ├── screens/              # today, workouts, nutrition, protocol, analytics
│   │   └── utils/                # async_loader (retry/submit_task), constants, feedback, logger
│   ├── assets/                   # PWA-ассеты: index.html, manifest.json, icons/
│   ├── scripts/                  # github-pages-build.sh (пока без Uplink/flet-charts), make_icons.py
│   ├── build.sh                  # локальная сборка статики (временно не поддерживается)
│   ├── .python-version           # Python 3.14.11
│   ├── pyproject.toml            # зависимости (Uplink[aiohttp], flet-charts) + dev ruff/pyright
│   ├── uv.lock
│   └── Dockerfile
└── README.md
```

## Функциональность

Во всех пяти разделах — плавные переходы, нативные графики `flet-charts` с подсказками
и редкими подписями осей, skeleton-загрузка (Shimmer) с повтором при сбое сети,
компактные сообщения об ошибках API и выбор даты «День/Месяц/Год» без сдвига часового пояса.

- **Сегодня** — прогресс дня (кольцо), метрики (вес с Δ, сон, энергия, аппетит,
  настроение, самочувствие — тап открывает нижний лист со слайдером), питание
  (6 прогресс-баров), протокол с быстрой отметкой «✓», ежедневные проверки
  (активность, шаги, подъём, комментарий, стресс) и «Закрыть день» с диалогом
  о незавершённых пунктах.
- **Тренировки** — тренировка дня: добавление упражнений и сетов (вес × повторы,
  RIR, отдых), список сетов с тонажем.
- **Питание** — цели дня по типу дня (training/rest/refeed), раскладка факт/цель/осталось/%,
  5 приёмов пищи, поиск продуктов с пересчётом нутриентов под порцию, вкладки
  «Избранные»/«Недавние», ручное создание продукта, рецепты, копирование приёмов
  с произвольной даты, интерактивные графики ккал/Б/Ж/У за 7/30/90 дней.
- **Протокол** — препараты по времени суток, быстрая отметка, форма приёма
  (доза + единица, время, для инъекций — зона/сторона/реакция), защита от дублей
  (окно 5 минут), остатки на складе, авто-ротация зон инъекций.
- **Аналитика** — календарь месяца, вес (линейный график + скользящие средние 7/30 дней + Δ),
  тренировки (столбчатый график недельного тоннажа, топ упражнений по 1RM), питание
  (средние ккал/Б/Ж/У, кольцевая диаграмма макросов, дни выше лимита), протокол
  (недельное выполнение, топ пропусков, предупреждения об остатках), анализы
  (маркеры с флагами low/normal/high, ручной ввод анализов и маркеров).

## iOS PWA

`frontend/assets/` переопределяет дефолтные файлы flet-web:

- `assets/index.html` — iOS-меты (`viewport-fit=cover`, `apple-mobile-web-app-capable`,
  `status-bar-style: black-translucent`, `theme-color: #0F1115`), тёмный экран загрузки;
- `assets/manifest.json` — ASCEND, standalone, portrait, фон `#0F1115`;
- `assets/icons/*` — иконки 192/512 (включая maskable), apple-touch-icon и
  `favicon.png`. Иконки закоммичены в git; регенерировать их нужно только при
  смене логотипа: `uv run --project frontend --python 3.14.11 --frozen python frontend/scripts/make_icons.py`
  (нужен matplotlib).

Установка на iPhone: Safari → Поделиться → «На экран „Домой"».

## Бизнес-логика (бэкенд)

- Масштабирование нутриентов: `per_100g × (weight_g / 100)` для всех полей, включая микронутриенты.
- Выполнение дня: взвешенная сумма протокол + тренировка + питание + метрики (веса в `core/config.py`).
- Тоннаж: сумма `weight × reps` по рабочим сетам (без разминочных), считается на сервере.
- 1RM (Эпли): `weight × (1 + reps / 30)`.
- Ротация инъекций: зона с самой старой датой последнего использования.
- Защита от дублей: доза того же препарата в пределах ±5 минут → 409 с текстом предупреждения.
- Флаг анализа: value < ref_min → low, > ref_max → high, иначе normal (без референсов — None).

## Переменные окружения

| Переменная        | По умолчанию                                    | Назначение                              |
| ----------------- | ----------------------------------------------- | --------------------------------------- |
| `MONGODB_URI`     | `mongodb://localhost:27017`                     | строка подключения MongoDB              |
| `MONGODB_DB`      | `ascend`                                        | имя базы                                |
| `DEFAULT_USER_ID` | `64b000000000000000000001`                      | id дефолтного пользователя              |
| `ASCEND_API_URL`  | `https://backend-five-swart-37.vercel.app`      | адрес API для фронтенда                 |

Цели питания и веса выполнения дня задаются в `backend/app/core/config.py` (`nutrition_goals`, `completion_weights`).
