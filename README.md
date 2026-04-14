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

## 🛑 Остановка и очистка

```bash
# Остановка всех контейнеров
docker-compose down

# Остановка и удаление volumes (БД)
docker-compose down -v
```

## 🔧 Переменные окружения

Все переменные окружения определены в файле `.env`:

```env
# PostgreSQL
POSTGRES_USER=music_user           # Пользователь БД
POSTGRES_PASSWORD=secure_password  # Пароль БД

# Базы данных
MUSIC_DB=music_db                  # Имя БД для музыки
USER_DB=user_db                    # Имя БД для пользователей

# Внутренние сервисы (для docker-compose)
USER_SERVICE_URL=http://user-service:8002
MUSIC_SERVICE_URL=http://music-service:8001
```

**⚠️ ВАЖНО:** Никогда не коммитьте реальный `.env` файл в git! Используйте только `.env.example`.

## 📚 Структура проекта

```
.
├── docker-compose.yml          # Конфигурация всех сервисов
├── .env.example                # Пример конфигурации
├── nginx.conf                  # Конфиг API Gateway
├── init-db.sql                 # Инициализация БД
│
├── services/
│   ├── frontend/               # Веб-интерфейс
│   │   ├── index.html
│   │   ├── app.js
│   │   ├── style.css
│   │   ├── Dockerfile
│   │   └── nginx.conf
│   │
│   ├── music_service/          # Управление музыкой
│   │   ├── main.py             # FastAPI приложение
│   │   ├── models.py           # SQLAlchemy модели
│   │   ├── schemas.py          # Pydantic схемы
│   │   ├── database.py         # БД конфигурация
│   │   ├── requirements.txt
│   │   └── Dockerfile
│   │
│   ├── user_service/           # Управление пользователями
│   │   ├── main.py
│   │   ├── models.py
│   │   ├── schemas.py
│   │   ├── database.py
│   │   ├── requirements.txt
│   │   └── Dockerfile
│   │
│   └── recommendation_service/ # Генерация рекомендаций
│       ├── main.py
│       ├── client.py           # HTTP клиент для других сервисов
│       ├── engine.py           # Алгоритм рекомендаций
│       ├── schemas.py
│       ├── requirements.txt
│       └── Dockerfile
│
└── scripts/
    ├── seed_data.py             # Скрипт для заполнения БД (Python)
    ├── seed_data.bat            # Запуск на Windows (CMD)
    ├── seed_data.ps1            # Запуск на Windows (PowerShell)
    └── seed_data.sh             # Запуск на Linux/macOS (Bash)
```

## 💡 Best Practices применённые в проекте

✅ **API Gateway (NGINX)** - единая точка входа  
✅ **Переменные окружения** - конфигурация из .env  
✅ **Docker Networks** - изолированная сеть  
✅ **Health Checks** - проверка состояния сервисов  
✅ **CORS конфигурация** - контроль доступа  
✅ **.env.example** - безопасное распределение конфигурации  
✅ **.gitignore** - исключение чувствительных файлов  

## �️ Troubleshooting

### CSS файлы не загружаются
- ✅ **Решение:** Убедитесь что используется новый `nginx.conf` с правильной обработкой статических файлов
- Удалите старые контейнеры: `docker-compose down && docker-compose up --build`

### seed_data.py не подключается к БД
- ✅ **Решение:** Используйте скрипты `scripts/seed_data.ps1` (Windows) или `scripts/seed_data.sh` (Linux/macOS)
- Скрипты автоматически устанавливают правильные URL через API Gateway
- Убедитесь что `docker-compose up` запущен перед запуском seed_data

### Порты 8000-8002 недоступны
- ✅ **Это правильно!** Внутренние сервисы теперь доступны только через API Gateway на порту 80
- Используйте `http://localhost/api/*` вместо `http://localhost:8001`, `http://localhost:8002`

### БД не инициализируется
- ✅ **Решение:** Очистите volumes и переинициализируйте:
  ```bash
  docker-compose down -v
  docker-compose up --build
  ```

## �🔮 Future Improvements

- [ ] Добавить JWT аутентификацию
- [ ] Реализовать rate limiting
- [ ] Добавить логирование (ELK Stack)
- [ ] Реализовать кеширование (Redis)
- [ ] Мониторинг (Prometheus + Grafana)
- [ ] CI/CD pipeline (GitHub Actions)
- [ ] Kubernetes deployment

## 📝 Лицензия

MIT

## 👨‍💻 Контакты

По вопросам создания или развития проекта свяжитесь с командой разработки.
