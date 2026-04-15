# BeatQuest - AI Music Recommendation System

Микросервисное приложение для рекомендации музыки на основе предпочтений пользователя.

## 🏗️ Архитектура

```
┌─────────────┐
│  Frontend   │
│ (Port 3000) │
└──────┬──────┘
       │
       ▼
┌──────────────────┐
│  API Gateway     │
│   (NGINX 80)     │
└──────┬───────────┘
       │
   ┌───┴────────────────────┐
   │                         │
   ▼                         ▼
┌────────────────┐    ┌────────────────┐
│ Music Service  │    │  User Service  │
│  (8001)        │    │   (8002)       │
└────────┬───────┘    └────────┬───────┘
         │                      │
         │    ┌─────────────┐   │
         │    │  Database   │   │
         │    │ PostgreSQL  │   │
         │    └─────────────┘   │
         │                      │
         └──────────┬───────────┘
                    │
                    ▼
         ┌─────────────────────┐
         │ Recommendation      │
         │ Service (8000)      │
         └─────────────────────┘
```

## 🚀 Быстрый старт

### Предварительные требования
- Docker 20.10+
- Docker Compose 2.0+

### 1. Подготовка окружения

```bash
# Скопируйте пример конфигурации
cp .env.example .env

# Отредактируйте .env если нужно (опционально)
# nano .env
```

### 2. Запуск приложения

```bash
# Сборка и запуск всех сервисов
docker-compose up --build

# Или в фоне
docker-compose up -d --build
```

### 3. Проверка статуса

```bash
# Просмотр логов
docker-compose logs -f

# Проверка контейнеров
docker-compose ps
```

### 4. Загрузка тестовых данных (опционально)

После запуска всех сервисов вы можете загрузить тестовые данные:

**Windows (Command Prompt или PowerShell):**
```bash
scripts\seed_data.bat
# или
.\scripts\seed_data.ps1
```

**Linux/macOS (Bash):**
```bash
bash scripts/seed_data.sh
```

Это заполнит БД с 50 тестовыми треками и 5 пользователями.

## 📍 Доступные URL'ы

После запуска приложение доступно по следующим адресам:

| Компонент | URL | Описание |
|-----------|-----|---------|
| **Frontend** | http://localhost | Web интерфейс |
| **Music API** | http://localhost/api/docs | Swagger для Music Service |
| **User API** | http://localhost/api/user-docs | Swagger для User Service |
| **Recommendation API** | http://localhost/api/recommendation-docs | Swagger для Recommendation Service |

## 🔌 API Endpoints

### Music Service
```
GET  /api/music/tracks/              - Получить все треки
POST /api/music/tracks/              - Создать новый трек
GET  /api/music/tracks/{id}          - Получить трек по ID
```

### User Service
```
POST /api/users/                     - Создать пользователя
GET  /api/users/{id}                 - Получить пользователя
POST /api/users/{id}/interactions/   - Записать взаимодействие
GET  /api/users/{id}/interactions/   - Получить взаимодействия
```

### Recommendation Service
```
GET  /api/recommendations/{user_id}  - Получить рекомендации
GET  /api/health                     - Проверка здоровья
```