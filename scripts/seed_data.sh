#!/bin/bash
# Повторная инициализация демо-данных через API Gateway.

export API_BASE_URL="http://localhost/api"

cd "$(dirname "$0")/.."
python scripts/seed_data.py
