@echo off
REM Запуск скрипта seed_data через API Gateway (Windows CMD)

REM Убедитесь что docker-compose up запущен!

setlocal enabledelayedexpansion

set MUSIC_URL=http://localhost/api/music
set USER_URL=http://localhost/api/users

echo 🌱 Seeding data через API Gateway...
echo Music Service: %MUSIC_URL%
echo User Service: %USER_URL%
echo.

cd /d "%~dp0.."
python scripts/seed_data.py

endlocal
pause
