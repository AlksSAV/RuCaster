#!/bin/bash
# Скрипт инициализации RuCaster на Raspberry Pi
set -e

echo "=== RuCaster Setup ==="

# Обновление системы
echo "[1/5] Обновление системы..."
sudo apt update && sudo apt upgrade -y

# Установка зависимостей
echo "[2/5] Установка зависимостей..."
sudo apt install -y python3 python3-venv python3-pip git curl nodejs npm

# Создание пользователя и каталога приложения
echo "[3/5] Создание пользователя rucaster..."
sudo useradd --create-home --shell /bin/bash rucaster 2>/dev/null || true
sudo mkdir -p /opt/rucaster
sudo chown rucaster:rucaster /opt/rucaster

# Клонирование репозитория: /opt/rucaster — корень репозитория,
# backend и frontend лежат внутри него (так их ждут systemd-юниты).
if [ ! -d "/opt/rucaster/.git" ]; then
    echo "  Клонирую репозиторий..."
    sudo -u rucaster git clone https://github.com/YOUR-USERNAME/RuCaster.git /opt/rucaster
else
    echo "  Репозиторий уже существует"
fi

# Настройка виртуального окружения
cd /opt/rucaster/backend
if [ ! -d ".venv" ]; then
    sudo -u rucaster python3 -m venv .venv
    sudo -u rucaster .venv/bin/pip install --upgrade pip
    sudo -u rucaster .venv/bin/pip install -e ".[dev]"
fi

# Настройка .env
if [ ! -f ".env" ]; then
    sudo -u rucaster cp ../.env.example .env
    # I-006: приложение не стартует с плейсхолдером JWT-секрета — генерируем сразу
    SECRET=$(python3 -c "import secrets; print(secrets.token_urlsafe(48))")
    sudo -u rucaster sed -i "s|^JWT_SECRET_KEY=.*|JWT_SECRET_KEY=${SECRET}|" .env
    sudo chmod 600 .env
    echo "  Создан .env со случайным JWT_SECRET_KEY"
fi

# Сборка фронтенда (adapter-node → frontend/build/index.js)
echo "[4/5] Сборка фронтенда..."
cd /opt/rucaster/frontend
if [ ! -d "node_modules" ]; then
    sudo -u rucaster npm ci --no-fund --no-audit
fi
sudo -u rucaster npm run build

# Настройка systemd: backend (API + NTRIP) и web (SvelteKit)
echo "[5/5] Установка systemd-сервисов..."
sudo cp /opt/rucaster/deploy/systemd/rucaster.service /etc/systemd/system/
sudo cp /opt/rucaster/deploy/systemd/rucaster-web.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable rucaster rucaster-web
sudo systemctl restart rucaster rucaster-web

echo ""
echo "=== Установка завершена ==="
echo "  API:      http://127.0.0.1:8001"
echo "  Web UI:   http://127.0.0.1:3000  (наружу — через nginx, см. deploy/nginx.conf)"
echo "  NTRIP:    localhost:2101"
echo "  Статус:   sudo systemctl status rucaster rucaster-web"
echo "  Логи:     sudo journalctl -u rucaster -u rucaster-web -f"
