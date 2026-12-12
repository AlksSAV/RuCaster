<#
.SYNOPSIS
    Подготовка рабочего места RuCaster на Windows (аналог scripts/setup.sh).

.DESCRIPTION
    Идемпотентная подготовка к разработке. Ничего не устанавливает в систему
    и не требует прав администратора:

      [1/4] поиск Python 3.12+ (python или py -3.12);
      [2/4] backend\.venv — создаётся при отсутствии, зависимости из pyproject.toml;
      [3/4] backend\.env — копируется из .env.example, JWT_SECRET_KEY генерируется
            (с плейсхолдером приложение не стартует, см. I-006);
      [4/4] frontend — npm ci, если node_modules отсутствует.

.PARAMETER SkipFrontend
    Не трогать frontend (пропустить шаг npm ci).

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\setup.ps1

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\setup.ps1 -SkipFrontend
#>

[CmdletBinding()]
param(
    [switch]$SkipFrontend
)

$ErrorActionPreference = 'Stop'

$ProjectDir = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $ProjectDir 'backend'
$FrontendDir = Join-Path $ProjectDir 'frontend'
$VenvDir = Join-Path $BackendDir '.venv'
$VenvPython = Join-Path $VenvDir 'Scripts\python.exe'
$EnvFile = Join-Path $BackendDir '.env'
$EnvExample = Join-Path $ProjectDir '.env.example'

# Найти интерпретатор Python 3.12+ среди доступных в PATH.
# Prefix — аргументы, которые подставляются перед остальными (для `py` это
# -3.12, чтобы не поймать Python 2.x или 3.11). Возвращает $null, если нет suit.
function Resolve-Python {
    $candidates = @(
        [pscustomobject]@{ Exe = 'python'; Prefix = @() },
        [pscustomobject]@{ Exe = 'py'; Prefix = @('-3.12') }
    )
    foreach ($candidate in $candidates) {
        if (-not (Get-Command $candidate.Exe -ErrorAction SilentlyContinue)) { continue }
        # Код Python — без двойных кавычек: PowerShell 5.1 не экранирует их при
        # передаче аргумента нативной команде, и строка кода приходит обрезанной.
        $pyArgs = @($candidate.Prefix) + @('-c', "import sys; print('%d.%d' % sys.version_info[:2])")
        try {
            $version = & $candidate.Exe @pyArgs 2>$null
        }
        catch {
            $version = $null
        }
        if (-not $version) { continue }
        $parts = "$version".Trim().Split('.')
        if ($parts.Count -lt 2) { continue }
        if ([int]$parts[0] -eq 3 -and [int]$parts[1] -ge 12) {
            return [pscustomobject]@{
                Exe = $candidate.Exe
                Prefix = @($candidate.Prefix)
                Version = "$version".Trim()
            }
        }
    }
    return $null
}

# Запустить внешнюю команду и остановиться на ненулевом коде возврата.
function Invoke-Native {
    param(
        [Parameter(Mandatory = $true)][string]$Exe,
        [Parameter(Mandatory = $true)][string[]]$Arguments,
        [Parameter(Mandatory = $true)][string]$Description
    )
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "$Description завершилось с кодом $LASTEXITCODE"
    }
}

Write-Host '=== RuCaster Setup (Windows) ==='

if (-not (Test-Path $BackendDir)) {
    throw "Не найден каталог backend: $BackendDir"
}

# --- [1/4] Python ---
Write-Host '[1/4] Проверка Python...'
$python = Resolve-Python
if (-not $python) {
    throw @'
Не найден Python 3.12+. Установите его:
  winget install Python.Python.3.12
или с https://www.python.org/downloads/ (галочка "Add python.exe to PATH").
'@
}
Write-Host "  Python $($python.Version) ($($python.Exe))"

# --- [2/4] виртуальное окружение backend ---
Write-Host '[2/4] Виртуальное окружение backend...'
if (-not (Test-Path $VenvPython)) {
    Write-Host '  Создаю .venv...'
    Push-Location $BackendDir
    try {
        Invoke-Native -Exe $python.Exe -Description 'python -m venv .venv' `
            -Arguments (@($python.Prefix) + @('-m', 'venv', '.venv'))
        Write-Host '  Ставлю зависимости: pip install -e ".[dev]"...'
        Invoke-Native -Exe $VenvPython -Description 'pip install --upgrade pip' `
            -Arguments @('-m', 'pip', 'install', '--upgrade', 'pip')
        Invoke-Native -Exe $VenvPython -Description 'pip install -e ".[dev]"' `
            -Arguments @('-m', 'pip', 'install', '-e', '.[dev]')
    }
    finally {
        Pop-Location
    }
}
else {
    Write-Host '  .venv уже есть — пропускаю (для пересоздания удалите backend\.venv)'
}

# --- [3/4] .env ---
Write-Host '[3/4] Конфигурация backend\.env...'
if (-not (Test-Path $EnvFile)) {
    Copy-Item $EnvExample $EnvFile
    $secret = & $VenvPython -c 'import secrets; print(secrets.token_urlsafe(48))'
    if (-not $secret) {
        throw 'Не удалось сгенерировать JWT_SECRET_KEY'
    }
    # Пишем без BOM: pydantic-settings читает .env как UTF-8.
    $lines = Get-Content $EnvFile | ForEach-Object {
        if ($_ -like 'JWT_SECRET_KEY=*') { "JWT_SECRET_KEY=$($secret.Trim())" } else { $_ }
    }
    [System.IO.File]::WriteAllLines($EnvFile, $lines, (New-Object System.Text.UTF8Encoding($false)))
    Write-Host '  Создан .env со случайным JWT_SECRET_KEY'
}
else {
    Write-Host '  .env уже есть — пропускаю'
}

# --- [4/4] frontend ---
if ($SkipFrontend) {
    Write-Host '[4/4] Frontend пропущен (-SkipFrontend)'
}
elseif (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    Write-Warning 'npm не найден — фронтенд пропущен. Поставьте Node.js LTS (winget install OpenJS.NodeJS.LTS) и повторите.'
}
else {
    Write-Host '[4/4] Frontend...'
    if (-not (Test-Path (Join-Path $FrontendDir 'node_modules'))) {
        Push-Location $FrontendDir
        try {
            Invoke-Native -Exe 'npm' -Description 'npm ci' -Arguments @('ci', '--no-fund', '--no-audit')
        }
        finally {
            Pop-Location
        }
    }
    else {
        Write-Host '  node_modules уже есть — пропускаю'
    }
}

Write-Host ''
Write-Host '=== Установка завершена ==='
Write-Host '  Запуск backend:   powershell -ExecutionPolicy Bypass -File scripts\run-dev.ps1'
Write-Host '  Запуск фронтенда: cd frontend; npm run dev'
Write-Host '  API: http://127.0.0.1:8001    NTRIP: localhost:2101'