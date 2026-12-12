<#
.SYNOPSIS
    Запуск RuCaster в режиме локальной разработки (аналог scripts/run-dev.sh).

.DESCRIPTION
    Готовит окружение (setup.ps1 -SkipFrontend: venv, .env со случайным
    JWT_SECRET_KEY) и стартует backend — HTTP API и NTRIP-сервер.
    Остановка — Ctrl+C.

    Фронтенд запускается отдельным окном: cd frontend; npm run dev

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\run-dev.ps1
#>

[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'

$ProjectDir = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $ProjectDir 'backend'
$VenvPython = Join-Path $BackendDir '.venv\Scripts\python.exe'

Write-Host '=== Запуск RuCaster (dev) ==='

& (Join-Path $PSScriptRoot 'setup.ps1') -SkipFrontend

if (-not (Test-Path $VenvPython)) {
    throw "Не найден интерпретатор venv: $VenvPython"
}

Push-Location $BackendDir
try {
    Write-Host 'Запуск сервера...'
    & $VenvPython -m app.main
    if ($LASTEXITCODE -ne 0) {
        throw "Сервер завершился с кодом $LASTEXITCODE"
    }
}
finally {
    Pop-Location
}