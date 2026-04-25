# ── Стадия 1: сборка React-приложения ──────────────────────────────────────
# Используем официальный Node.js образ на базе Alpine (минимальный размер)
FROM node:20-alpine AS builder

WORKDIR /app
ARG VITE_API_URL=/api
ARG VITE_AUTH_DEBUG=false
ENV VITE_API_URL=${VITE_API_URL}
ENV VITE_AUTH_DEBUG=${VITE_AUTH_DEBUG}

# Сначала копируем только package.json чтобы кешировать слой с зависимостями.
# Docker будет переиспользовать этот кеш пока package.json не изменится.
COPY package*.json ./
RUN npm ci --silent

# Теперь копируем весь исходный код и собираем production-build
COPY . .
RUN npm run build
# Результат: папка /app/dist со статическими файлами


# ── Стадия 2: раздача через Nginx ───────────────────────────────────────────
# Финальный образ содержит только Nginx + собранные файлы (без Node.js)
FROM nginx:1.27-alpine

# Копируем собранное приложение из стадии сборки
COPY --from=builder /app/dist /usr/share/nginx/html

# Наш кастомный nginx конфиг для SPA (обработка React-роутинга)
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
