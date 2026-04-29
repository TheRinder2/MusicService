# AGENTS.md

## Проект

BeatQuest — музыкальный дипломный проект в формате микросервисного приложения.

Основные части:

- `frontend/` — пользовательский React + Vite frontend
- `admin-panel/` — административный React + Vite frontend
- `services/music_service/` — FastAPI-сервис каталога музыки и admin API
- `services/user_service/` — FastAPI-сервис пользователей, auth, лайков, истории, подписок и плейлистов
- `services/recommendation_service/` — FastAPI-сервис рекомендаций
- `nginx/` — конфигурация API Gateway
- `scripts/` — сиды, импорт данных и вспомогательные скрипты
- `test_data/` — тестовые медиафайлы

## Общие правила работы

- Делай минимальные, точечные изменения под задачу.
- Не переименовывай файлы, папки, exports, routes и API без явной необходимости.
- Не меняй структуру проекта, если задача прямо этого не требует.
- Не вноси unrelated formatting churn в старые файлы.
- Сохраняй существующий стиль кода и организацию модулей.
- Соблюдай настройки форматирования из `.editorconfig`.
- Для сложных фич и значимых рефакторингов используй ExecPlan из `PLANS.md` от дизайна до реализации.
- Добавляй короткие комментарии только там, где поведение или ответственность модуля неочевидны.
- Не коммить секреты и реальные credentials. Используй `.env.example` для документирования переменных.
- Не трогай `node_modules/`, `dist/`, `.venv/`, `.pytest_cache/`, `__pycache__/` и Docker volumes.

## Безопасность изменений

- Даже при полном доступе не выполняй destructive-команды без явного подтверждения пользователя.
- Destructive-команды включают: удаление файлов и папок, `git reset --hard`, `git clean`, force push, очистку Docker volumes, удаление баз данных и массовые миграции с потерей данных.
- Перед таким действием кратко объясни, что будет удалено или изменено, и дождись прямого согласия.
- Если можно решить задачу безопасным способом, выбирай безопасный способ.

## MCP-инструменты

- Если задача связана с OpenAI API, Codex, ChatGPT, моделями или Agents SDK, используй `openaiDeveloperDocs` для актуальной официальной документации.
- Если задача требует актуальной документации по библиотекам и фреймворкам, используй `context7`.
- Если задача затрагивает frontend/admin UI и нужен браузерный smoke-test, используй `playwright`.
- Не храни MCP API-ключи, токены и другие секреты в репозитории.

## Команды

Основной запуск всего проекта:

```bash
docker compose up -d --build
```

Проверить контейнеры:

```bash
docker compose ps
```

Остановить окружение:

```bash
docker compose down
```

Повторная генерация демо-данных:

```bash
python scripts/seed_data.py
```

Массовый импорт локальной музыки:

```bash
python scripts/import_music_library.py
```

Frontend build:

```bash
cd frontend
npm run build
```

Admin panel build:

```bash
cd admin-panel
npm run build
```

Backend tests:

```bash
cd services/music_service
pytest

cd ../user_service
pytest
```

## Архитектурные правила

- Frontend и admin-panel должны ходить к backend через API Gateway, а не напрямую к сервисам.
- Публичный frontend использует `/api` и `/media`.
- Admin panel работает с music admin API через `/api/music` и `X-Admin-Token`.
- `music-service` отвечает за каталог, аудио, обложки, артистов, альбомы и жанры.
- `user-service` отвечает за пользователей, auth, лайки, историю, подписки, плейлисты и пользовательские сигналы.
- `recommendation-service` получает данные по HTTP от других сервисов и не должен читать чужие базы напрямую.
- `music-service` и `user-service` используют разные базы данных PostgreSQL.
- Медиа должны храниться в MinIO и отдаваться через `/media`, а не добавляться в frontend assets.

## Backend guidelines

- Backend написан на FastAPI, SQLAlchemy 2.0, Pydantic 2 и Alembic.
- Схемы API держи в `schemas.py`, модели БД — в `models.py`, настройки — в `config.py`.
- При изменении структуры БД добавляй Alembic migration в соответствующем сервисе.
- Не ломай существующие response shapes: frontend и admin-panel завязаны на текущие поля.
- Для auth/debug-функций учитывай `AUTH_DEBUG_ENABLED`; debug-only endpoint'ы не должны быть доступны в production-режиме.
- Для admin API music-service сохраняй проверку `X-Admin-Token`.

## Frontend guidelines

- Frontend написан на React 18 + Vite без TypeScript.
- Пользовательский frontend находится в `frontend/src`.
- Admin panel находится в `admin-panel/src`.
- Сохраняй текущий визуальный стиль и UX-паттерны.
- Не добавляй новые UI-библиотеки без необходимости.
- Для API-запросов используй существующие helper'ы и текущие base URL/env-переменные.
- После изменений во frontend или admin-panel запускай соответствующий `npm run build`.

## Testing expectations

- Для backend-изменений запускай тесты соответствующего сервиса через `pytest`.
- Для frontend/admin изменений запускай `npm run build`.
- Для изменений Docker/Nginx/API Gateway проверяй `docker compose up -d --build` и health/status контейнеров.
- Если проверку невозможно выполнить локально, явно укажи причину в итоговом сообщении.
