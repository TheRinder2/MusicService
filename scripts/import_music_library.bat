@echo off
REM Массовый импорт альбомов из test_data/import через admin API.

setlocal enabledelayedexpansion

if "%API_BASE_URL%"=="" set API_BASE_URL=http://localhost/api

cd /d "%~dp0.."
python scripts/import_music_library.py

endlocal
