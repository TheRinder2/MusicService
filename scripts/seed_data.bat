@echo off
REM Повторная инициализация демо-данных через API Gateway.

setlocal enabledelayedexpansion

set API_BASE_URL=http://localhost/api

cd /d "%~dp0.."
python scripts/seed_data.py

endlocal
