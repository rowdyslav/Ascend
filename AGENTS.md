# ASCEND — руководство для coding-агентов

## Обзор проекта

ASCEND — MVP персонального мобильного трекера здоровья, тренировок, питания, протокола приёма препаратов и лабораторных анализов. Основной интерфейс — русскоязычный Flet web/PWA с пятью разделами: «Сегодня», «Тренировки», «Питание», «Протокол», «Аналитика».

Авторизации и регистрации нет. Все запросы API работают с одним пользователем по умолчанию, создаваемым при запуске бэкенда. MongoDB хранит как справочники, так и пользовательские записи.

Адреса, указанные в проекте:

- frontend: <https://rowdyslav.github.io/Ascend/> — **временно несовместим** со статической сборкой GitHub Pages/Pyodide после перехода на Sensei (см. «Сборка и деплой»); поддерживаемые режимы frontend сейчас — **native и Docker**;
- API: <https://backend-five-swart-37.vercel.app>, Swagger: `/docs`.

Подробное пользовательское описание находится в `README.md`. Обязательные обходные решения для Flet собраны в `frontend/COMPAT.md`.

## Стек и архитектура выполнения

- Целевая и проверенная версия Python — **3.14.11** (CPython). Она зафиксирована в `backend/.python-version`, `frontend/.python-version`, обоих `Dockerfile` (`python:3.14.11-slim`) и GitHub Actions (`actions/setup-python`). В `backend/pyproject.toml` указано `requires-python = ">=3.14.11,<3.15"`, в `frontend/pyproject.toml` — `>=3.14.11,<3.15`.
- Последний стабильный CPython 3.15.3 не подходит для чистого запуска всего проекта: Vercel официально поддерживает Python 3.12–3.14, стабильный Flet/Pyodide исполняет браузерный код на Python 3.14, а актуальный Beanie 2.x требует Python `<3.14`. Поэтому проект остаётся на CPython 3.14.11 и Beanie 1.30.0; prerelease-версии Pyodide не используются.
- `backend/`: FastAPI 0.168.1, Uvicorn 0.57.0, Beanie 1.30.0, Motor 3.7.1, PyMongo 4.20.3, Pydantic 2.14.4 и pydantic-settings 2.16.4 (минимальные/проверенные версии целевого стека). Настроены строгие Ruff и Pyright (`typeCheckingMode = "strict"`), текущее состояние — 0 ошибок; инструменты запускаются изолированно через `uvx` и не входят в runtime-зависимости.
- `frontend/`: Flet 1.1.4, декларативный синхронный клиент **Sensei 0.1.1.post3**, **HTTPX 0.27.2** (через `[tool.uv] override-dependencies`), matplotlib 3.11.2 для PNG-графиков. В `[dependency-groups] dev` добавлены `ruff>=0.17.7` и `pyright>=1.1.414` (также `strict`, 0 ошибок).
- Конфликт метаданных HTTPX во frontend: Flet 1.1.4 декларирует `httpx>=0.28.1` на native, а Sensei 0.1.1.post3 закрепляет `httpx<0.28.0`. В `frontend/pyproject.toml` задан `[tool.uv] override-dependencies = ["httpx>=0.27.2,<0.28.0"]` (Flet использует HTTPX только в `flet/auth`, совместимом с 0.27.2). `uv sync` работает штатно; `uv pip check` **ожидаемо** сообщает о metadata mismatch, пока Sensei не ослабит ограничение версии.
- База данных: MongoDB 7 в Docker Compose; в production предполагается внешняя MongoDB, например Atlas.
- Зависимости управляются через `uv`. Это два независимых Python-проекта с отдельными `pyproject.toml` и закоммиченными `uv.lock`; корневого манифеста или `uv`-workspace нет. Node.js, package.json и JavaScript-фреймворк не используются.

`backend/app/main.py` создаёт FastAPI-приложение, CORS и middleware с `X-Request-ID`. В `lifespan` вызываются `init_db()` и `close_db()`: инициализация Beanie, создание пользователя по умолчанию и сид стартовых данных. Роутеры подключаются через `backend/app/api/routes/__init__.py`.

`frontend/app/main.py` применяет общую тему, создаёт один `ApiClient` (синхронный декларативный Sensei-клиент) и переключает экраны через нижнюю навигацию. Маршруты API (35 штук) описаны в `frontend/app/api_routes.py`, типизированные модели ответов `APIModel` — в `frontend/app/api_types.py`, а адаптер upstream-ответов (`list`/`null`/ошибки) и typed decorators — в `frontend/app/sensei_adapter.py`. Базовый URL API по умолчанию задан в `frontend/app/api_client.py` и переопределяется переменной `ASCEND_API_URL` в native/Docker-режимах.

## Структура кода

```text
backend/
├── app/
│   ├── main.py                 # FastAPI, lifespan, CORS, request ID, /health
│   ├── core/
│   │   ├── config.py           # Settings, MongoDB, цели питания, веса выполнения дня
│   │   └── db.py               # Motor, init_beanie, datetime.time encoder, сид
│   ├── models/                 # Beanie Document и встроенный Nutrients
│   ├── schemas/__init__.py     # Все входные Pydantic DTO
│   ├── api/routes/
│   │   ├── days.py             # Сводка дня и закрытие дня
│   │   ├── body_metrics.py     # Список и upsert метрик по дате
│   │   ├── workouts.py         # Тренировки, упражнения, сеты, история
│   │   ├── nutrition.py        # Продукты, приёмы пищи, записи, дневник
│   │   ├── protocol.py         # Препараты, дозы, остатки, ротация инъекций
│   │   ├── lab.py              # Анализы, маркеры, история и сравнение
│   │   └── analytics.py        # Календарь, вес, питание, выполнение протокола
│   └── services/
│       ├── common.py           # default_user_id, ObjectId, get_document, dto
│       ├── days.py             # Создание Day и пересчёт completion_pct
│       ├── workouts.py         # Тоннаж, 1RM Эпли, предыдущий максимум
│       ├── nutrition.py        # Масштабирование и суммирование нутриентов
│       ├── protocol.py         # Расписание и число ожидаемых приёмов
│       └── seed.py             # Стартовые продукты, протокол, тренировки, анализ
├── .python-version
├── pyproject.toml
├── uv.lock
└── Dockerfile

frontend/
├── app/
│   ├── main.py                 # Точка входа и порядок пяти экранов
│   ├── api_client.py           # Синхронный декларативный Sensei ApiClient и ApiError
│   ├── api_routes.py           # 35 декларативных маршрутов API Sensei
│   ├── api_types.py            # Типизированные APIModel ответов API
│   ├── sensei_adapter.py       # Адаптер upstream list/null/errors и typed decorators
│   ├── theme.py                # Тёмная design system, цвета, типографика, отступы
│   ├── screens/                # today, workouts, nutrition, protocol, analytics
│   ├── components/             # Карточки, кнопки, поля, sheets, графики, body map, loading
│   └── utils/                  # Неблокирующая асинхронная загрузка, snackbar, логгер, константы
├── assets/                     # index.html, manifest и закоммиченные PWA-иконки
├── scripts/
│   ├── github-pages-build.sh   # Подготовка статического бандла (временно несовместим с Sensei)
│   └── make_icons.py           # Ручная регенерация иконок
├── build.sh
├── COMPAT.md
├── .python-version
├── pyproject.toml
├── uv.lock
└── Dockerfile
```

`docker-compose.yml` описывает `mongo`, `api` и `frontend`, именной volume `mongo_data`, порты и синхронизацию исходников через Compose Watch (`develop.watch`) вместо bind mounts. Оба `Dockerfile` используют `python:3.14.11-slim` и `ghcr.io/astral-sh/uv:latest`, cache mount для кэша `uv` и отдельный слой установки зависимостей (`uv sync --frozen --no-install-project`) до копирования `app`; контекст сборки ограничен усиленными `.dockerignore`. `.github/workflows/deploy-pages.yml` — единственный workflow CI/CD в репозитории (публикация статического Pages-бандла временно несовместима с текущим frontend).

## Запуск и команды разработки

Команды Python запускайте через `uv`, из каталога соответствующего подпроекта. Проверенная версия Python 3.14.11 закреплена в `.python-version` каждого подпроекта; для воспроизведения проверенной конфигурации явно передавайте `--python 3.14.11`, особенно если `uv` по умолчанию находит более новую версию (например, 3.15).

### Полный стек в Docker

Обычный запуск из собранного образа (bind mounts не используются):

```bash
docker compose up --build
```

Для разработки с автоматической синхронизацией исходников используйте Compose Watch:

```bash
docker compose up --watch
# либо в два шага:
docker compose up -d --build && docker compose watch
```

Правила Watch в `docker-compose.yml`:

- `backend/app` → `sync+restart` в `/app/app` (с `initial_sync: true`, игнорируются `__pycache__` и `*.pyc`);
- `frontend/app` → `sync` в `/app/app` (Flet запущен с `--recursive` и сам перезагружает изменения; игнорируются `__pycache__`, `*.pyc`, `.flet`);
- `frontend/assets` → `sync+restart` в `/app/assets`;
- `pyproject.toml`, `uv.lock` или `Dockerfile` любого подпроекта → `rebuild` образа.

После запуска:

- frontend: <http://localhost:8550>;
- API/Swagger: <http://localhost:8000/docs>;
- health endpoint: <http://localhost:8000/health>.

Compose передаёт frontend `ASCEND_API_URL=http://api:8000`, а API — параметры локальной MongoDB. Для проверки синтаксиса конфигурации:

```bash
docker compose config --quiet
```

### Бэкенд без Docker

Требуется доступная MongoDB на `localhost:27017` либо другая `MONGODB_URI`:

```bash
cd backend
uv sync --frozen --python 3.14.11
uv run --python 3.14.11 --frozen uvicorn app.main:app --reload --port 8000
```

### Фронтенд без Docker

В отдельном терминале:

```bash
cd frontend
uv sync --frozen --python 3.14.11
ASCEND_API_URL=http://localhost:8000 PYTHONPATH=. uv run --python 3.14.11 --frozen flet run --web --port 8550 app/main.py
```

Последняя форма команды с inline-переменными рассчитана на POSIX shell/Git Bash. Без `ASCEND_API_URL` frontend обращается к опубликованному production API. В Docker переменные уже заданы, `PYTHONPATH=/app` установлен в образе.

### Переменные окружения

| Переменная        | Значение по умолчанию                      | Использование                                    |
| ----------------- | ------------------------------------------ | ------------------------------------------------ |
| `MONGODB_URI`     | `mongodb://localhost:27017`                | Строка подключения backend к MongoDB             |
| `MONGODB_DB`      | `ascend`                                   | Имя базы данных                                  |
| `DEFAULT_USER_ID` | `64b000000000000000000001`                 | ObjectId единственного пользователя по умолчанию |
| `ASCEND_API_URL`  | `https://backend-five-swart-37.vercel.app` | Базовый URL API во frontend                      |

Backend читает `.env` через `SettingsConfigDict`; файлы `.env` исключены в `.gitignore`. `DEFAULT_USER_ID` должен быть корректным MongoDB ObjectId. Frontend получает `ASCEND_API_URL` из окружения процесса, а не из `.env`.

### Инициализация и сброс данных

При каждом старте API проверяет пользователя по умолчанию и независимо заполняет только пустые соответствующие коллекции: 20 продуктов плюс вода, 8 элементов протокола, 6 упражнений, 3 тренировки Push/Pull/Legs, 1 анализ с 10 маркерами. Это не миграции и не повторный полный сид уже заполненной базы.

Полное пересоздание локальных данных и стека:

```bash
docker compose down -v && docker compose up --build
```

`down -v` удаляет volume `mongo_data` и все локальные данные MongoDB.

## Сборка и деплой

### Статический frontend / GitHub Pages

**Статус: временно несовместимо.** После перехода frontend на Sensei 0.1.1.post3 статическая сборка для GitHub Pages/Pyodide не поддерживается: генерируемый publish `requirements.txt` ещё не содержит Sensei и закрепляет старый HTTPX. Поддерживаемые режимы запуска frontend сейчас — **native и Docker**. Не утверждайте, что GitHub Pages работает, и не выполняйте передеплой Pages до отдельной миграции publish-зависимостей.

Ниже описан существующий процесс сборки, который будет адаптирован при передеплое:

```bash
cd frontend
uv sync --frozen --python 3.14.11
./build.sh
```

Результат создаётся в `frontend/dist/` и игнорируется Git. `build.sh` вызывает `scripts/github-pages-build.sh`. Скрипт:

1. очищает `build/`, `dist/` и `__pycache__`;
2. копирует `app/` и `assets/` во временный publish context;
3. создаёт entry-шим `main.py`, сохраняющий пакет `app` внутри `app.tar.gz`;
4. создаёт отдельный `requirements.txt` для Pyodide;
5. запускает `flet publish` с `BASE_URL` (по умолчанию `/Ascend/`) и hash route strategy.

Не заменяйте этот процесс прямой публикацией `app/main.py`: это ломает импорты `from app.*` в собранном Pyodide-приложении. Версии во временном `requirements.txt` должны разрешаться стабильным bundled Pyodide (Python 3.14), поставляемым с Flet 1.1.4; при необходимости диапазон matplotlib там шире, чем нативная зависимость в `pyproject.toml`, чтобы `micropip` не падал в рантайме. Prerelease-версии Pyodide не используются.

Workflow `.github/workflows/deploy-pages.yml` запускается на push в `main` и вручную через `workflow_dispatch`. Он устанавливает Python 3.14.11 и uv, выполняет `uv sync --project frontend --frozen`, собирает `frontend/dist` и публикует GitHub Pages. В репозитории должен быть выбран Pages Source = GitHub Actions.

PWA-иконки уже закоммичены. Регенерируйте их только при смене логотипа:

```bash
cd frontend
uv run --python 3.14.11 --frozen python scripts/make_icons.py
```

### Backend / Vercel

Vercel-проект должен использовать `backend/` как Root Directory. Отдельного `vercel.json` нет: Vercel обнаруживает ASGI-приложение `app.main:app`. Vercel официально поддерживает Python 3.12–3.14: в dashboard (**Settings → General → Python Version**) выбирается minor-версия **3.14**, а точный patch-релиз контролируется платформой. Также должны быть заданы `MONGODB_URI`, `MONGODB_DB`, `DEFAULT_USER_ID`.

```bash
cd backend
vercel
vercel --prod
```

# Global Python Rules (Ponytail + Kimi Code)

Применяются ко всему Python-коду `backend/` и `frontend/`. При любом расхождении с общими правилами приоритет имеют проектные файлы ASCEND: `.python-version` (`3.14.11`), `pyproject.toml`, `uv.lock` и описанные ниже инварианты.

- **Context**: Apply these rules strictly to all Python projects and Python codebases (в ASCEND — строго к `backend/` и `frontend/`).
- **Language & Stack**: Python 3.15+ by default (or the highest compatible patch pinned in the project's `.python-version`, e.g., 3.14.11 where upstream deploy/runtime requires it). Always use `pyproject.toml` and `uv` (never `requirements.txt` unless a legacy build tool strictly mandates an exported lock).
  - **Приоритет в ASCEND**: проектный `.python-version` (`backend/.python-version` и `frontend/.python-version` = **3.14.11**) и `requires-python` (`>=3.14.11,<3.15` в backend) имеют явный приоритет над общим дефолтом Python 3.15+. Не переходите на Python 3.15: Vercel поддерживает 3.12–3.14, стабильный Flet/Pyodide работает на Python 3.14, Beanie закреплён на 1.30.0.
  - **Исключение для `requirements.txt`**: временный сгенерированный `requirements.txt` в `frontend/scripts/github-pages-build.sh` для `flet publish` (Pyodide / `micropip`) — штатный legacy/generated build requirement и подпадает под исключение. Ручные `requirements.txt` в репозитории не создавайте; зависимости управляются только через `pyproject.toml` и `uv` (`uv.lock`, `--frozen`).
- **Imports**: 99% use explicit `from module import item` instead of whole-module imports (1% exception only when whole-module import is cleaner, e.g., `re`, `json`, `sys`). Сохраняйте пакетные импорты `from app.*`.
- **Code Style**: Strictly KISS, DRY, Pythonic. Russian docstrings are allowed for modules, classes, and public functions; zero inline comments unless marking `shortcut: <limit>, <when to upgrade>`. Обязательные обходные решения Flet 1.1.4 фиксируйте в `frontend/COMPAT.md`.
- **No Unrequested Tests**: Never generate unit-test suites, `pytest` configs, or `tests/` directories; use a single `assert` self-check only for critical non-trivial logic (parsers, money, security). Это соответствует текущему состоянию ASCEND: автоматических тестов и pytest в репозитории нет; штатная проверка — Ruff, Pyright `strict`, `compileall`, `sh -n`, `docker compose config` и функциональные проверки API/UI (см. «Проверка изменений»).
- **Minimalism**: Prefer stdlib and already installed dependencies (`pyproject.toml`) before adding new packages. Не добавляйте новые пакеты ради нескольких строк кода; используйте уже закреплённые версии стека.
- **Delegation**: Always delegate multi-file exploration, refactoring, and verification to parallel sub-agents via the `Agent` tool. При делегировании передавайте сабагентам этот блок правил, приоритет Python 3.14.11 и запрет на несанкционированные тесты и новые зависимости.

## Соглашения и инварианты кода

### Backend

- Соблюдайте строгий стиль: модули `app.*`, async endpoints, полные аннотации типов (`str | None`, `list[...]`), FastAPI `Query` и зависимости через `Annotated`, сравнения полей Beanie в запросах через `operator.eq` / `operator.ne`. Ruff и Pyright `strict` должны оставаться на 0 ошибок.
- Все Beanie `Document` экспортируются из `app/models/__init__.py`; новую корневую модель нужно добавить в `ALL_MODELS`. `Nutrients` — встроенная Pydantic-модель и не регистрируется в Beanie.
- Индексы объявлены в `class Settings` моделей. Системы миграций нет; изменения схемы и уникальных индексов требуют отдельного учёта существующих данных.
- Входные DTO централизованы в `app/schemas/__init__.py`, наследуются от `DTO` с `extra="forbid"`; числовые ограничения задаются через `Field`.
- Ответы документов преобразуются через `app.services.common.dto`: JSON-safe dump и замена `_id` на `id`. Для строковых идентификаторов используются `object_id()` и `get_document()`, дающие ответы 422/404.
- Новый роутер нужно импортировать и добавить в `ROUTERS` в `app/api/routes/__init__.py`.
- Общие вычисления находятся в `services`. Изменения, влияющие на день, должны вызывать `refresh_completion()` после записи, как это делают метрики, тренировки, питание и дозы.
- Правило доступности элемента протокола централизовано в `item_is_due()` и используется представлением дня, расписанием, выполнением и аналитикой. Не создавайте расходящиеся копии этого правила.
- `core/db.py` изменяет внутренний `beanie.odm.utils.encoder.DEFAULT_CUSTOM_ENCODERS`, чтобы `datetime.time` сохранялось как `HH:MM:SS`, и сохраняет UTC/time round-trip. При обновлении Beanie или PyMongo необходимо проверить round-trip полей `time` и UTC-дат.
- Базовые цели питания продублированы в `backend/app/core/config.py` и `frontend/app/utils/constants.py`; при изменении базовых значений синхронизируйте обе стороны. UI дополнительно применяет множители типов дня `rest`/`refeed` через `goals_for()`.

Ключевая бизнес-логика, которую нужно сохранять согласованной:

- нутриенты порции: `per_100g × weight_g / 100`, включая необязательные микронутриенты;
- тоннаж: сумма `weight_kg × reps` только для неразминочных сетов;
- 1RM Эпли: `weight_kg × (1 + reps / 30)`;
- выполнение дня: взвешенные protocol/workout/nutrition/checks, веса в `Settings.completion_weights`;
- повторная доза того же препарата в пределах ±5 минут возвращает 409, если не передан `force_duplicate`;
- остаток уменьшается только для статуса `taken` и совпадающей единицы дозы;
- ротация инъекций выбирает зону с самой старой последней датой использования;
- маркер получает `low`/`high`/`normal` по референсам либо `None`, если референсов нет.

### Frontend

- Экран — фабрика `(page, api, navigate) -> ft.Control`. Порядок `SCREENS` в `app/main.py` должен соответствовать `TABS` в `components/bottom_nav.py`; `navigate` принимает индекс вкладки.
- `ApiClient` (`app/api_client.py`) — синхронный декларативный клиент **Sensei 0.1.1.post3**. Новые маршруты добавляйте в `app/api_routes.py` (35 маршрутов), типы ответов описывайте через `APIModel` в `app/api_types.py`, а нормализацию upstream-ответов (`list`/`null`/ошибки) и typed decorators держите в `app/sensei_adapter.py`.
- Экраны вызывают типизированные методы `ApiClient` и работают с атрибутами `APIModel`. Синхронные вызовы `ApiClient` блокирующие: сетевую загрузку и построение экрана выполняйте вне UI thread через `load_screen()` либо паттерн `page.run_task` + `asyncio.to_thread`, с показом/скрытием loading overlay. Прямой блокирующий запрос в event loop останавливает анимацию интерфейса.
- Все обращения к API выполняйте через `ApiClient`; прямые вызовы `httpx` в экранах и компонентах не используются. HTTPX 0.27.2 закреплён через `[tool.uv] override-dependencies` для совместимости Sensei и Flet (см. «Стек и архитектура выполнения»).
- Используйте общие компоненты, `theme.py`, `show_snack()` и `show_bottom_sheet()` вместо дублирования оформления. Тексты интерфейса и сообщения ошибок — на русском.
- Состояние экранов обычно хранится в замыканиях фабрики; перерисовка выполняется через `draw()`/`navigate()`. Избранные продукты и рецепты во frontend (Flet 1.1.4) хранятся только в памяти текущей app session, а не в постоянном клиентском хранилище.
- Графики строятся matplotlib с backend `Agg`, закрываются после сохранения и передаются в Flet как base64 PNG.
- При добавлении или удалении обхода ошибок Flet обновляйте `frontend/COMPAT.md`.

Особенности Flet, задокументированные в `COMPAT.md` (поддерживайте их актуальность для Flet 1.1.4):

1. `ft.SegmentedButton.selected` должен быть списком, например `selected=[str(period_days)]`; set не сериализуется msgpack.
2. Радиус передаётся ключевым аргументом: `ft.RoundedRectangleBorder(radius=12)`.
3. Не помещайте `expand=True`-дочерний элемент внутрь `Row(wrap=True)`; используйте отдельную non-wrap строку или фиксированные ширины.

## Проверка изменений

В репозитории по-прежнему нет автоматических unit-тестов, тестовых зависимостей и конфигурации pytest. GitHub Actions только собирает статический frontend (публикация Pages временно несовместима с текущим кодом); backend CI отсутствует. Не заявляйте о прохождении несуществующего test suite.

В обоих подпроектах настроены строгие **Ruff** и **Pyright** (`typeCheckingMode = "strict"`, `pythonVersion = "3.14"`, `line-length = 120`), текущее состояние — 0 ошибок. Обязательная статическая проверка:

Backend (Ruff и Pyright не входят в зависимости проекта и запускаются изолированно через `uvx` из каталога `backend/`):

```bash
cd backend
uvx ruff check app
uvx ruff format --check app
uvx pyright
```

Frontend (инструменты установлены в `[dependency-groups] dev`: `ruff>=0.17.7`, `pyright>=1.1.414`):

```bash
cd frontend
uv sync --frozen --python 3.14.11
uv run --python 3.14.11 --frozen ruff check app
uv run --python 3.14.11 --frozen ruff format --check app
uv run --python 3.14.11 --frozen pyright
```

`uv sync` во frontend работает штатно; `uv pip check` **ожидаемо** сообщает о metadata mismatch из-за `[tool.uv] override-dependencies` для HTTPX 0.27.2 (Sensei требует `<0.28.0`, Flet декларирует `>=0.28.1`). Сохраняйте этот override до тех пор, пока Sensei не ослабит ограничение версии HTTPX.

Дополнительная проверка синтаксиса Python, shell-скриптов и Compose:

```bash
cd backend && uv run --python 3.14.11 --frozen python -m compileall -q app
cd ../frontend && uv run --python 3.14.11 --frozen python -m compileall -q app scripts

sh -n frontend/build.sh frontend/scripts/github-pages-build.sh
docker compose config --quiet
```

Для функциональной проверки запустите Docker stack (`docker compose up --build` или `docker compose up --watch`) и проверьте `/health`, `/docs`, запрос `/days/today` (он проходит через MongoDB и сид) и frontend на `:8550`. Для изменений API проверьте соответствующий запрос через Swagger; для UI — затронутый экран, загрузку, ошибку соединения и повторное открытие/перерисовку. Проверка статической сборки `frontend/build.sh` и GitHub Pages временно не применима до миграции publish-зависимостей на Sensei.

## Безопасность и данные

- Это однопользовательская модель без аутентификации, а CORS разрешает все origins, methods и headers (`allow_credentials=False`). Публичный API содержит персональные медицинские и тренировочные данные; не считайте текущую схему изоляцией пользователей.
- Многие операции получают записи через общий `get_document()` только по ObjectId. При добавлении авторизации или нескольких пользователей необходимо добавить проверки владения для всех вложенных объектов и ID, а не только фильтровать списки по `default_user_id`.
- Строки подключения и другие секреты передавайте только через окружение/Vercel settings. Не коммитьте `.env`, токены или реальные медицинские данные; стартовый сид содержит демонстрационные значения.
- API добавляет `X-Request-ID` к ответам и логирует необработанные ошибки с этим идентификатором. Сохраняйте существующую обработку `ApiError` во frontend, чтобы детали API отображались пользователю без падения сессии.
