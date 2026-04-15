# BeatQuest Frontend v2 — React + Vite

Полноценный музыкальный сервис-интерфейс, аналог Spotify / Яндекс Музыки.

## 🎨 Особенности дизайна

- **Тёмная тема** — Obsidian (#0A0918) + тёплый коралловый акцент (#FF6B47)
- **Светлая тема** — тёплый кремовый (#F2EDE3) + насыщенный коралл (#E0461A)
- **Шрифты** — Syne (заголовки) + DM Sans (текст)
- Плеер всегда тёмный (как у Spotify) вне зависимости от выбранной темы
- Переключение темы сохраняется в localStorage

## 📁 Структура

```
src/
├── main.jsx                    # Точка входа React
├── App.jsx                     # Корневой компонент, layout, стейт плеера
├── index.css                   # Вся дизайн-система (CSS-переменные, компоненты)
├── data/
│   └── mockData.js             # Тестовые данные (треки, плейлисты, артисты)
└── components/
    ├── Icons.jsx               # SVG-иконки (без внешних зависимостей)
    ├── AlbumArt.jsx            # Градиентные обложки
    ├── Sidebar.jsx             # Левая навигационная панель
    ├── Header.jsx              # Верхняя панель (поиск, тема, профиль)
    ├── Player.jsx              # Нижний плеер с прогресс-баром и громкостью
    ├── TrackRow.jsx            # Строка трека в таблице
    └── views/
        ├── HomeView.jsx        # Главная (приветствие, рекомендации, жанры)
        ├── SearchView.jsx      # Поиск (фильтры, результаты)
        └── LibraryView.jsx     # Медиатека (плейлисты, альбомы, артисты)
```

## 🚀 Запуск

```bash
# 1. Установить зависимости
npm install

# 2. Запуск dev-сервера (hot reload)
npm run dev
# → http://localhost:5173

# 3. Production-сборка
npm run build
# → папка dist/
```

## 🐳 Docker

Используется multi-stage build: Node.js для сборки, Nginx для раздачи.

```bash
# Сборка образа
docker build -t frontend .

# Запуск на порту 8080
docker run -p 8080:80 frontend
```

В `docker-compose.yml` заменить секцию `frontend`:

```yaml
frontend:
  build: ./services/frontend   # ← папка с этим Dockerfile
  container_name: frontend
  ports:
    - "8080:80"
  networks:
    - app-network
```

## 🔌 Подключение к API

Когда бэкенд будет готов, заменить mock-данные реальными вызовами в:
- `src/data/mockData.js` → удалить / заменить
- `src/components/views/HomeView.jsx` → добавить `useEffect` + `fetch`
- `src/components/views/SearchView.jsx` → подключить поиск через API
- `src/App.jsx` → переключить `onPlay` на реальные треки

Конфиг URL уже настроен в `window.API_CONFIG` (из старого `index.html`),
либо использовать Vite env: `import.meta.env.VITE_API_URL`.

## 📦 Зависимости

```json
{
  "react": "^18.3",
  "react-dom": "^18.3",
  "@vitejs/plugin-react": "^4.3",
  "vite": "^5.4"
}
```

Намеренно минимальный набор — никаких UI-библиотек, всё написано с нуля.
