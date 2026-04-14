# Запуск скрипта seed_data через API Gateway (Windows PowerShell)

# Убедитесь что docker-compose up запущен!

$env:MUSIC_URL = "http://localhost/api/music"
$env:USER_URL = "http://localhost/api/users"

Write-Host "🌱 Seeding data через API Gateway..." -ForegroundColor Green
Write-Host "Music Service: $env:MUSIC_URL"
Write-Host "User Service: $env:USER_URL"
Write-Host ""

$scriptPath = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location "$scriptPath\.."

python scripts/seed_data.py
