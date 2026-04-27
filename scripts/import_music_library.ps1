# Массовый импорт альбомов из test_data/import через admin API.

$env:API_BASE_URL = if ($env:API_BASE_URL) { $env:API_BASE_URL } else { "http://localhost/api" }

$scriptPath = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location "$scriptPath\.."

python scripts/import_music_library.py
