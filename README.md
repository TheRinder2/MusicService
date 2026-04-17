# BeatQuest

BeatQuest теперь работает как локально запускаемая микросервисная система для дипломного проекта: React + Vite фронтенд подключён к реальному REST API через `api-gateway`, данные хранятся в PostgreSQL, а аудио и обложки отдаются из MinIO через S3-compatible storage.

## Архитектура

### Сервисы

- `frontend` — готовый React/Vite интерфейс со страницами `Home`, `Search`, `Library`, `Profile`, detail-view и player.
- `admin-panel` — отдельный React/Vite frontend для администрирования каталога: загрузка, обзор, поиск, редактирование и удаление треков.
- `api-gateway` — Nginx reverse proxy, единая точка входа для браузера по путям `/api/...` и `/media/...`.
- `music-service` — каталог артистов, альбомов, треков, жанров, home-feed, поиск и ссылки на медиа.
- `user-service` — демо-аутентификация, профиль, лайки, история, подписки на артистов, пользовательские плейлисты и взаимодействия.
- `recommendation-service` — объяснимые рекомендации на основе лайков, истории, подписок, плейлистов и популярности.
- `db` — PostgreSQL с двумя отдельными базами: `beatquest_music` и `beatquest_users`.
- `minio` — S3-compatible object storage для аудиофайлов и обложек.

### Почему архитектура является микросервисной

- У каждого сервиса своя чёткая зона ответственности и свой контейнер.
- `music-service` и `user-service` владеют разными базами данных, а не общей схемой.
- Фронтенд общается только с `api-gateway`, а межсервисное взаимодействие идёт по HTTP внутри Docker-сети.
- `recommendation-service` не читает чужие таблицы напрямую, а получает сигналы через API.
- Хранение бинарных объектов вынесено в отдельный инфраструктурный компонент `MinIO`, а не в БД или фронтенд.

## Что нужно фронтенду и как это закрыто

### Экран `Home`

- `GET /api/music/home` — популярные треки, новые альбомы, жанры, популярные артисты.
- `GET /api/users/me/history` — история прослушивания для блока recent/quick access.
- `GET /api/recommendations/{user_id}` — персонализированные треки для первой подборки.

### Экран `Search`

- `GET /api/music/search?q=...` — поиск по трекам, альбомам и артистам.
- `GET /api/music/genres` — обзор жанров.
- Пользовательские плейлисты подмешиваются из `GET /api/users/me/playlists`.

### Экран `Library`

- `GET /api/users/me/playlists`
- `GET /api/users/me/likes`
- `GET /api/music/albums`
- `GET /api/music/artists`
- `GET /api/music/tracks`

### `Player`

- Реальные `audioUrl` приходят из `music-service`.
- Аудио отдается через gateway по `/media/audio/...`.
- История прослушивания фиксируется через `POST /api/users/me/history`.

## Реализованные API

### Music Service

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
- `POST /admin/upload-track`
- `GET /admin/overview`
- `GET /admin/tracks`
- `PATCH /admin/tracks/{track_id}`
- `DELETE /admin/tracks/{track_id}`

### User Service

- `GET /health`
- `POST /auth/register`
- `POST /auth/login`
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
- `GET /internal/users/{user_id}/signals`

### Recommendation Service

- `GET /health`
- `GET /recommendations/{user_id}`

## Технологии

- Backend: `FastAPI`, `SQLAlchemy 2.0`, `Alembic`
- Frontend: `React`, `Vite`, `JavaScript/JSX`
- Database: `PostgreSQL`
- Object Storage: `MinIO`
- Infrastructure: `Docker`, `Docker Compose`, `Nginx`

## Локальный запуск

1. Убедитесь, что Docker Desktop запущен.
2. Из корня проекта выполните:

```bash
docker compose up -d --build
```

3. Откройте:
   - приложение: `http://localhost`
   - админ-панель: `http://localhost/admin/`
   - Swagger music-service: `http://localhost/api/docs/music`
   - Swagger user-service: `http://localhost/api/docs/users`
   - Swagger recommendation-service: `http://localhost/api/docs/recommendations`
   - MinIO console: `http://localhost:9001`

### Демо-данные

- фронтенд автоматически логинится в демо-пользователя
- логин: `demo@beatquest.local`
- пароль: `demo12345`

### Повторная инициализация демо-данных

```bash
python scripts/seed_data.py
```

## Загрузка настоящей музыки

Теперь это можно делать не только через raw API, но и через отдельную админ-панель `http://localhost/admin/`.

`music-service` поддерживает admin upload API для загрузки реальных аудиофайлов и обложек сразу в MinIO и PostgreSQL.

### Защита

- Заголовок: `X-Admin-Token`
- Значение по умолчанию: `beatquest-admin`
- Настраивается через `MUSIC_ADMIN_TOKEN` в [.env](</c:/Users/Some/Desktop/Diplom Project/.env>)

### Endpoint

```http
POST /api/music/admin/upload-track
Content-Type: multipart/form-data
```

### Поля формы

- `title`
- `artist_name`
- `album_title`
- `genre_name`
- `year`
- `gradient`
- `plays_count`
- `track_number`
- `followers_count`
- `artist_bio` опционально
- `audio_file` обязательно
- `cover_file` опционально

### Пример для Windows

```powershell
curl.exe -X POST "http://localhost/api/music/admin/upload-track" `
  -H "X-Admin-Token: beatquest-admin" `
  -F "title=My Real Track" `
  -F "artist_name=My Artist" `
  -F "album_title=My Album" `
  -F "genre_name=Electronic" `
  -F "year=2026" `
  -F "gradient=4" `
  -F "plays_count=0" `
  -F "track_number=1" `
  -F "followers_count=0" `
  -F "artist_bio=Independent demo artist" `
  -F "audio_file=@C:\path\to\track.mp3" `
  -F "cover_file=@C:\path\to\cover.jpg"
```

### Что делает endpoint

- загружает аудиофайл и обложку в MinIO
- определяет длительность аудио
- создаёт жанр, артиста и альбом при необходимости
- создаёт запись трека в `music-service`
- сразу возвращает объект трека в том же формате, который понимает фронтенд

Windows-обёртки тоже сохранены:

- `scripts/seed_data.ps1`
- `scripts/seed_data.bat`

## Что уже проверено

- `python -m compileall services/music_service services/user_service services/recommendation_service`
- `npm.cmd run build` в `frontend`
- `docker compose up -d`
- `GET http://localhost`
- `GET http://localhost/api/music/home`
- `POST http://localhost/api/users/auth/login`
- `GET http://localhost/media/audio/neon-genesis.wav`
- `python scripts/seed_data.py`

## Архитектурные компромиссы

- Для MVP рекомендации строятся по простым эвристикам, а не ML-модели: это легче объяснить на защите и проще сопровождать.
- API gateway реализован на Nginx как reverse proxy без отдельной бизнес-логики.
- Демо-данные автоматически создаются сервисами при пустой БД, чтобы проект можно было показать сразу после запуска.
- Фронтенд сохранил существующую локальную навигацию и структуру UI; менялись в основном источники данных и player/audio layer.
- Админ-панель вынесена в отдельный frontend-сервис, но использует существующие backend-сервисы вместо отдельного `admin-service`, чтобы не плодить лишнюю серверную прослойку без реальной бизнес-необходимости.
- Изменение плейлистов защищено на backend: редактировать и менять состав можно только у плейлистов, принадлежащих текущему пользователю.

## Что можно улучшить в будущем

- добавить отдельные роутеры/сервисные слои внутри сервисов и полноценные unit/integration tests
- вынести auth в отдельный auth-service при дальнейшей декомпозиции
- добавить refresh tokens и logout
- добавить загрузку пользовательских обложек и треков через административный API
- расширить recommendation-service до гибридной модели с offline feature generation
- добавить observability: structured logs, metrics, tracing
