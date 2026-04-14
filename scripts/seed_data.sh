#!/bin/bash
# Запуск скрипта seed_data через API Gateway

# Убедитесь что docker-compose up запущен!

export MUSIC_URL="http://localhost/api/music"
export USER_URL="http://localhost/api/users"

echo "🌱 Seeding data через API Gateway..."
echo "Music Service: $MUSIC_URL"
echo "User Service: $USER_URL"
echo ""

cd "$(dirname "$0")/.."
python scripts/seed_data.py
