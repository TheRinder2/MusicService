# BeatQuest

BeatQuest — музыкальный дипломный проект в формате микросервисного приложения. Пользовательский интерфейс работает на `React + Vite`, backend разбит на отдельные сервисы, данные хранятся в `PostgreSQL`, а аудио и обложки отдаются из `MinIO` через `Nginx API Gateway`.

В проекте есть два фронтенда:

- `frontend` — пользовательское приложение с каталогом, поиском, библиотекой, профилем и плеером
- `admin-panel` — отдельная административная панель для управления каталогом

## Что уже умеет проект

### Пользовательское приложение

- смотреть домашнюю страницу с популярными треками, новыми альбомами, жанрами и артистами
- искать треки, альбомы и артистов
- воспроизводить реальные аудиофайлы
- ставить лайки, вести историю прослушивания и подписываться на артистов
- создавать и редактировать свои плейлисты
- получать рекомендации на основе лайков, истории, подписок и популярности
- запускать персональную “Волну” в режимах спокойной, бодрой, фокусной, исследовательской и знакомой очереди
- использовать “Волну” с учетом анализа реального звучания трека, а не только жанра или названия

### Админ-панель

- загружать реальные аудиофайлы и обложки в каталог
- редактировать и удалять треки
- фильтровать каталог по поиску, артисту, альбому, жанру и году
- листать каталог постранично
- слушать превью прямо в админке
- редактировать справочники артистов, альбомов и жанров
- удалять пустые сущности, если после изменений они больше не используются

## Архитектура

### Сервисы

- `frontend` — пользовательский React/Vite frontend
- `admin-panel` — административный React/Vite frontend
- `api-gateway` — `Nginx`, единая точка входа по путям `/api/*`, `/media/*`, `/admin/*`
- `music-service` — каталог музыки и административное управление контентом
- `user-service` — пользователи, лайки, история, подписки, плейлисты, взаимодействия
- `recommendation-service` — гибридные ML-рекомендации по каталогу и пользовательским сигналам
- `audio-analysis-service` — offline-анализ звучания треков для режимов “Волны”
- `db` — `PostgreSQL` c двумя базами: `beatquest_music` и `beatquest_users`
- `minio` — S3-compatible storage для аудио и изображений
- `minio-init` — инициализация bucket и публичного доступа к медиа
- `mailpit` — локальный SMTP inbox и web UI для проверки auth-писем

### Почему это микросервисная схема

- у каждого сервиса отдельная зона ответственности и отдельный контейнер
- `music-service` и `user-service` используют разные базы данных
- фронтенды работают только через `api-gateway`
- `recommendation-service` получает сигналы по HTTP, а не читает чужую БД напрямую
- медиа вынесены в отдельное хранилище, а не лежат в файловой системе фронтенда или в таблицах БД

## Структура репозитория

```text
.
├─ admin-panel/                 # административный frontend
├─ frontend/                    # пользовательский frontend
├─ nginx/                       # gateway-конфиги
├─ scripts/                     # сиды и вспомогательные скрипты
├─ services/
│  ├─ music_service/            # каталог музыки + admin API
│  ├─ user_service/             # пользователи и библиотека
│  ├─ recommendation_service/   # рекомендации
│  └─ audio_analysis_service/   # анализ audio features для Волны
├─ test_data/                   # тестовые медиафайлы
├─ docker-compose.yml
└─ README.md
```

## Технологии

- Backend: `FastAPI`, `SQLAlchemy 2.0`, `Pydantic`, `Alembic`
- Frontend: `React 18`, `Vite`, `JavaScript/JSX`
- Data: `PostgreSQL`
- Media storage: `MinIO`
- Infrastructure: `Docker Compose`, `Nginx`

## Локальный запуск

### 1. Подготовка

- убедитесь, что установлен и запущен Docker Desktop
- при необходимости скопируйте `.env.example` в `.env`

### 2. Запуск проекта

```bash
docker compose up -d --build
```

### 3. Что открыть после запуска

- пользовательский frontend: `http://localhost`
- админ-панель: `http://localhost/admin/`
- Swagger через gateway по умолчанию закрыт; для локальной разработки можно временно подключить `nginx/conf.d/api_docs.dev.conf.example`
- MinIO S3 API для локальных скриптов: `http://localhost:9000`
- MinIO Console: `http://localhost:9001`
- Mailpit Inbox: `http://localhost:8025`

## Переменные окружения

Основные переменные уже есть в `.env.example`.

```env
APP_ENV=development
ALLOWED_ORIGINS=http://localhost,http://127.0.0.1

POSTGRES_USER=beatquest
POSTGRES_PASSWORD=change-me-postgres-password

MUSIC_DATABASE_URL=postgresql://beatquest:change-me-postgres-password@db:5432/beatquest_music
USER_DATABASE_URL=postgresql://beatquest:change-me-postgres-password@db:5432/beatquest_users

MUSIC_SERVICE_PORT=8001
USER_SERVICE_PORT=8002
RECOMMENDATION_SERVICE_PORT=8000
AUDIO_ANALYSIS_SERVICE_PORT=8003

MUSIC_SERVICE_HOST=music-service:8001
USER_SERVICE_HOST=user-service:8002
USER_SERVICE_URL=http://user-service:8002

MINIO_ROOT_USER=beatquest
MINIO_ROOT_PASSWORD=change-me-minio-password
MINIO_BUCKET=beatquest-media
MINIO_ENDPOINT=http://minio:9000
MINIO_PUBLIC_BASE_URL=/media

JWT_SECRET=change-me-long-random-jwt-secret
INTERNAL_SERVICE_TOKEN=change-me-long-random-internal-service-token
ACCESS_TOKEN_TTL_MINUTES=15
REFRESH_TOKEN_TTL_DAYS=30
RESET_TOKEN_TTL_MINUTES=30
AUTH_DEBUG_ENABLED=true
MAIL_ENABLED=true
MAIL_HOST=mailpit
MAIL_PORT=1025
MAIL_USERNAME=
MAIL_PASSWORD=
MAIL_USE_TLS=false
MAIL_USE_SSL=false
MAIL_FROM_EMAIL=no-reply@beatquest.local
MAIL_FROM_NAME=BeatQuest
MAIL_TIMEOUT_SECONDS=10
COOKIE_SECURE=false
COOKIE_DOMAIN=
COOKIE_PATH=/api/users
COOKIE_SAME_SITE=lax
APP_BASE_URL=http://localhost
DEMO_EMAIL=demo@beatquest.local
DEMO_PASSWORD=change-me-demo-password
MUSIC_ADMIN_TOKEN=change-me-long-random-admin-token
MEDIA_ALLOWED_HOSTS=api-gateway,minio
MAX_AUDIO_BYTES=26214400

VITE_API_URL=/api
VITE_AUTH_DEBUG=false
```

Для `APP_ENV=production` сервисы откажутся стартовать с dev-секретами, wildcard CORS и пустым `INTERNAL_SERVICE_TOKEN`.

## Демо-доступ

### Пользователь

- email: `demo@beatquest.local`
- пароль: `demo12345`

Для локальной разработки можно использовать обычный логин демо-пользователя или `POST /api/users/auth/dev-login`, если включён `AUTH_DEBUG_ENABLED=true`.

Для reset password письма в локальной среде попадают в `Mailpit`: `http://localhost:8025`.

Важно: перед релизом `AUTH_DEBUG_ENABLED` должен быть выключен, а debug-only сценарии входа и выдачи reset URL не должны быть доступны.

### Админ-панель

- URL: `http://localhost/admin/`
- заголовок для raw API: `X-Admin-Token`
- настраивается через `MUSIC_ADMIN_TOKEN`
- в UI токен хранится только в памяти текущей вкладки и после refresh вводится заново

## Работа с демо-данными

### Массовый импорт локальной музыки

```bash
python scripts/import_music_library.py
```

Windows-обёртки:

- `scripts/import_music_library.ps1`
- `scripts/import_music_library.bat`

По умолчанию скрипт читает альбомы из `test_data/import`.

### Demo-каталог из Deezer preview

Для демонстрации “Волны” и ML-рекомендаций удобнее использовать много коротких реальных preview вместо нескольких тестовых файлов. Скрипт ниже собирает около 200 30-секундных превью из Deezer public API, скачивает обложки и импортирует треки через обычный admin API:

```bash
python scripts/reset_demo_music_catalog.py --confirm --delete-media --clear-user-signals
python scripts/fetch_deezer_preview_catalog.py --limit 200 --import
python scripts/analyze_audio_features.py --all
python scripts/seed_demo_recommendation_signals.py --profile electro
```

Можно сменить профиль сигналов для проверки персонализации:

```bash
python scripts/reset_demo_music_catalog.py --confirm --clear-user-signals
python scripts/seed_demo_recommendation_signals.py --profile rock
```

Скачанные preview и обложки пишутся в `test_data/import/deezer_preview_catalog`, эта папка ignored и не должна коммититься. Источник API: `https://developers.deezer.com/api`, список жанров: `https://api.deezer.com/genre`.

### Анализ звучания для “Волны”

После импорта каталога можно пересчитать audio features для всех треков. Это offline-действие: загрузка трека не блокируется анализом, а “Волна” использует готовые признаки, если они есть.

```bash
python scripts/analyze_audio_features.py --all
python scripts/report_audio_features.py
```

Пересчет одного трека:

```bash
python scripts/analyze_audio_features.py --track-id 441 --force
```

`audio-analysis-service` скачивает preview через `/media`, извлекает признаки через `librosa` и сохраняет в `music-service` scores `calmScore`, `energeticScore`, `focusScore`. Название трека, артист и альбом не используются для определения энергии; жанр остается только fallback для треков без анализа.

### Графики для диплома

Для разделов “Оценка качества рекомендаций” и “Оценка производительности, отказоустойчивости и масштабируемости” генерируются только два PNG:

```bash
python scripts/evaluate_recommendations.py --mode fixture --profiles all --output-dir artifacts/recommendation_evaluation
python scripts/render_recommendation_evaluation_report.py --output-dir artifacts/recommendation_evaluation --base-url http://localhost/api
```

Если `system_metrics.json` уже есть и нужно только перерисовать PNG без новых HTTP-проб:

```bash
python scripts/render_recommendation_evaluation_report.py --output-dir artifacts/recommendation_evaluation --skip-system-probe
```

Итоговые файлы:

- `artifacts/recommendation_evaluation/recommendation_quality.png`
- `artifacts/recommendation_evaluation/system_quality.png`

## API по сервисам

### Music Service

Публичные endpoint'ы:

- `GET /health`
- `GET /genres`
- `GET /artists`
- `GET /artists/{artist_id}`
- `GET /albums`
- `GET /albums/{album_id}`
- `GET /tracks`
- `GET /tracks/{track_id}`
- `GET /home`
- `GET /search?q=...`

Административные endpoint'ы:

- `GET /admin/overview`
- `GET /admin/options`
- `GET /admin/tracks`
- `PATCH /admin/tracks/{track_id}`
- `DELETE /admin/tracks/{track_id}`
- `PATCH /admin/artists/{artist_id}`
- `DELETE /admin/artists/{artist_id}`
- `PATCH /admin/albums/{album_id}`
- `DELETE /admin/albums/{album_id}`
- `PATCH /admin/genres/{genre_id}`
- `DELETE /admin/genres/{genre_id}`
- `POST /admin/upload-track`
- `POST /admin/upload-album`
- `POST /admin/tracks/{track_id}/analyze-audio`
- `GET /admin/audio-analysis/overview`

### User Service

- `GET /health`
- `POST /auth/register`
- `POST /auth/login`
- `POST /auth/refresh`
- `POST /auth/logout`
- `POST /auth/logout-all`
- `POST /auth/password-reset/request`
- `POST /auth/password-reset/confirm`
- `POST /auth/change-password`
- `POST /auth/dev-login` — только при `AUTH_DEBUG_ENABLED=true`
- `GET /me`
- `GET /me/likes`
- `POST /me/likes/{track_id}`
- `DELETE /me/likes/{track_id}`
- `GET /me/history`
- `POST /me/history`
- `GET /me/follows`
- `POST /me/follows/{artist_id}`
- `DELETE /me/follows/{artist_id}`
- `GET /me/playlists`
- `POST /me/playlists`
- `PATCH /me/playlists/{playlist_id}`
- `DELETE /me/playlists/{playlist_id}`
- `POST /me/playlists/{playlist_id}/tracks/{track_id}`
- `DELETE /me/playlists/{playlist_id}/tracks/{track_id}`
- `GET /me/interactions`
- `POST /me/interactions`
- `GET /internal/users/{user_id}/signals` — только с `X-Internal-Service-Token`
- `POST /internal/demo/reset-music-signals` — только с `X-Internal-Service-Token` и при `AUTH_DEBUG_ENABLED=true`
- `POST /internal/auth/verify-access-token` — только с `X-Internal-Service-Token`

### Recommendation Service

- `GET /health`
- `GET /recommendations/{user_id}` — только для текущего пользователя с `Authorization: Bearer ...`
- `GET /recommendations/{user_id}/wave?mode=calm|energetic|focus|discovery|familiar&limit=30` — только для текущего пользователя

## Как работает админская загрузка музыки

### Endpoint для одного трека

```http
POST /api/music/admin/upload-track
Content-Type: multipart/form-data
X-Admin-Token: <MUSIC_ADMIN_TOKEN>
```

### Поддерживаемые поля формы

- `title`
- `artist_name`
- `album_title`
- `genre_name`
- `year`
- `gradient`
- `track_number`
- `audio_file` — обязательно
- `cover_file` — опционально

### Что делает backend

- валидирует обязательные поля и диапазоны чисел
- читает длительность аудио из файла
- загружает аудио и обложку в `MinIO`
- создаёт жанр, артиста и альбом при необходимости
- создаёт запись трека в каталоге
- возвращает трек в формате, который понимает frontend

### Пример запроса для Windows

```powershell
curl.exe -X POST "http://localhost/api/music/admin/upload-track" `
  -H "X-Admin-Token: <MUSIC_ADMIN_TOKEN>" `
  -F "title=My Real Track" `
  -F "artist_name=My Artist" `
  -F "album_title=My Album" `
  -F "genre_name=Electronic" `
  -F "year=2026" `
  -F "gradient=4" `
  -F "track_number=1" `
  -F "audio_file=@C:\path\to\track.mp3" `
  -F "cover_file=@C:\path\to\cover.jpg"
```

### Endpoint для альбома целиком

```http
POST /api/music/admin/upload-album
Content-Type: multipart/form-data
X-Admin-Token: <MUSIC_ADMIN_TOKEN>
```

### Поддерживаемые поля формы

- `artist_name`
- `album_title`
- `genre_name`
- `year`
- `gradient`
- `manifest` — JSON с массивом треков
- `album_cover_file` — обязательная обложка альбома
- `audio_files` — несколько аудиофайлов
- `track_cover_files` — несколько картинок для треков

### Формат `manifest`

```json
{
  "tracks": [
    { "clientFileName": "01 - Intro.flac", "title": "Intro", "trackNumber": 1 },
    { "clientFileName": "02 - Night Drive.m4a", "title": "Night Drive", "trackNumber": 2 }
  ]
}
```

### Как сопоставляются обложки

- `album_cover_file` задаёт общую обложку релиза
- `track_cover_files` сопоставляются с аудио по одинаковому имени файла без расширения
- если личной обложки у трека нет, frontend использует fallback на `album_cover_file`

### Пример структуры папки для `import_music_library.py`

```text
test_data/import/
  some-album/
    album.json
    album-cover.png
    01 - Track One.mp3
    01 - Track One.webp
    02 - Track Two.flac
    02 - Track Two.jpg
```

`album.json`:

```json
{
  "artistName": "Artist Name",
  "albumTitle": "Album Title",
  "genreName": "Electronic",
  "year": 2026,
  "gradient": 4
}
```

### Пример raw API-запроса для Windows

```powershell
curl.exe -X POST "http://localhost/api/music/admin/upload-album" `
  -H "X-Admin-Token: <MUSIC_ADMIN_TOKEN>" `
  -F "artist_name=My Artist" `
  -F "album_title=Night Sessions" `
  -F "genre_name=Electronic" `
  -F "year=2026" `
  -F "gradient=4" `
  -F "manifest={\"tracks\":[{\"clientFileName\":\"01 - Intro.flac\",\"title\":\"Intro\",\"trackNumber\":1}]}" `
  -F "album_cover_file=@C:\path\to\album-cover.png" `
  -F "audio_files=@C:\path\to\01 - Intro.flac" `
  -F "track_cover_files=@C:\path\to\01 - Intro.jpg"
```

## Как данные используются на фронтенде

### Home

- `GET /api/music/home`
- `GET /api/users/me/history`
- `GET /api/recommendations/{user_id}`

### Search

- `GET /api/music/search?q=...`
- `GET /api/music/genres`
- `GET /api/users/me/playlists`

### Library

- `GET /api/users/me/playlists`
- `GET /api/users/me/likes`
- `GET /api/music/albums`
- `GET /api/music/artists`
- `GET /api/music/tracks`

### Player

- аудио приходит из `music-service` в поле `audioUrl`
- медиа отдаются через gateway по `/media/...`
- история прослушивания отправляется через `POST /api/users/me/history`

## Рекомендации и Волна

`recommendation-service` использует гибридный `scikit-learn` подход:

- строит item feature matrix по жанру, артисту, альбому, длительности, популярности и gradient
- собирает user profile vector из лайков, истории, подписок на артистов и плейлистов
- считает близость через cosine nearest neighbors
- делает diversity reranking, чтобы очередь не забивалась одним артистом
- для Волны применяет режимы `calm`, `energetic`, `focus`, `discovery`, `familiar`
- при наличии `audioFeatures` использует `calmScore`, `energeticScore` и `focusScore` как главный сигнал настроения

Runtime-рекомендации используют только внутренний каталог BeatQuest, чтобы все рекомендованные треки реально проигрывались через `/media`. Внешние датасеты используются для методологии и offline-экспериментов; подробнее см. `docs/recommendation-datasets.md`.

## Что важно в текущей админке

- список треков теперь поддерживает фильтрацию и пагинацию
- обычное редактирование трека больше не переписывает молча метаданные существующих артистов, альбомов и жанров
- backend удаляет осиротевшие альбомы, артистов и жанры, если после удаления или переноса трека они стали пустыми
- для справочников добавлены отдельные операции редактирования
- удаление артиста, альбома или жанра разрешено только если сущность больше нигде не используется

## Проверка проекта

Команды, которые имеет смысл прогонять локально:

```bash
python -m compileall services/music_service services/user_service services/recommendation_service services/audio_analysis_service
python -m pip install -r services/user_service/requirements-dev.txt
python -m pip install -r services/music_service/requirements-dev.txt
python -m pip install -r services/recommendation_service/requirements-dev.txt
python -m pip install -r services/audio_analysis_service/requirements-dev.txt
pytest services/user_service
pytest services/music_service
pytest services/recommendation_service
pytest services/audio_analysis_service
npm.cmd run build --prefix frontend
npm.cmd run build --prefix admin-panel
docker compose up -d --build
```

Пример быстрой проверки auth через gateway:

```powershell
curl.exe -X POST "http://localhost/api/users/auth/dev-login" `
  -c cookies.txt
```

Для `refresh`, `logout`, `logout-all` и `change-password` браузерный frontend автоматически отправляет CSRF cookie и заголовок `X-CSRF-Token`. При ручном `curl` этот заголовок нужно передавать самостоятельно.

Локальная проверка reset email:

```powershell
curl.exe -X POST "http://localhost/api/users/auth/password-reset/request" `
  -H "Content-Type: application/json" `
  -d "{\"email\":\"demo@beatquest.local\"}"
```

Потом письмо можно открыть в `Mailpit` на `http://localhost:8025`.

Cleanup auth-артефактов:

```bash
python services/user_service/cleanup.py
python -m pytest services/user_service/tests -q
```

## Архитектурные компромиссы

- рекомендации сделаны lightweight ML-based без тяжелого deep learning runtime
- gateway реализован на `Nginx` без отдельного API orchestration слоя
- админ-панель вынесена в отдельный frontend, но не в отдельный backend-сервис
- демонстрационные данные автоматически поднимаются сервисами при пустой базе
- auth пока остаётся внутри `user-service`, а не вынесен в отдельный сервис
- почтовая доставка пока реализована внутри `user-service` через SMTP-layer, а не вынесена в отдельный notification-service
- `Mailpit` используется только для локальной разработки; production SMTP-провайдер подключается через env
- `debugResetUrl` оставлен только для dev/test и должен быть отключён перед релизом

## Что можно развивать дальше

- вынести auth в отдельный сервис при дальнейшем дроблении системы
- вынести почту в отдельный notification-service, если письма начнут отправлять несколько сервисов
- расширить admin API до batch-операций по нескольким трекам сразу
- добавить observability: structured logs, metrics, tracing
- сделать отдельный аудит действий админа
