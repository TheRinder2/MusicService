# Повторная инициализация демо-данных через API Gateway.

$env:API_BASE_URL = "http://localhost/api"

$scriptPath = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location "$scriptPath\.."

python scripts/seed_data.py
