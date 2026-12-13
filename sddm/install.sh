#!/bin/bash
# Экран входа (SDDM) в том же виде, что и экран блокировки.
#
#   sudo sddm/install.sh            поставить
#   sudo sddm/install.sh --remove   убрать и вернуть прежнюю тему
#
# Сама тема кладётся в /usr/share/sddm/themes/glass и остаётся системной.
# Цвета и картинку при смене обоев пишет theme.py от обычного пользователя,
# поэтому для них заведена отдельная папка /var/lib/glass-login.
set -euo pipefail

REPO="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
ROOT="${DESTDIR:-}"     # DESTDIR=/tmp/x sddm/install.sh — разложить в подставной корень (для проверки)
THEME="$ROOT/usr/share/sddm/themes/glass"
DATA="$ROOT/var/lib/glass-login"
CONF="$ROOT/etc/sddm.conf.d/theme.conf"
# Прежняя настройка. Не в sddm.conf.d: SDDM читает оттуда все файлы подряд,
# с любым расширением, и копия перебила бы новую настройку.
KEPT="$ROOT/etc/sddm-theme.before-glass.conf"

if [ -z "$ROOT" ]; then
    if [ "$(id -u)" -ne 0 ]; then
        echo "нужны права root: sudo $0" >&2
        exit 1
    fi
    OWNER="${SUDO_USER:-}"
    if [ -z "$OWNER" ] || [ "$OWNER" = root ]; then
        echo "запускай через sudo от своего пользователя, не из-под root" >&2
        exit 1
    fi
fi

# ===== Убрать =====
if [ "${1:-}" = "--remove" ]; then
    if [ -f "$KEPT" ]; then
        mv "$KEPT" "$CONF"
    fi
    rm -rf "$THEME" "$DATA"
    echo "Тема экрана входа убрана."
    exit 0
fi

# ===== Тема =====
rm -rf "$THEME"
mkdir -p "$THEME/fonts"
cp "$REPO"/sddm/glass/{Main.qml,metadata.desktop,theme.conf} "$THEME/"
cp "$REPO"/fonts/{Manrope.ttf,lucide.ttf} "$THEME/fonts/"
# SDDM сам читает theme.conf.user поверх theme.conf
ln -sfn /var/lib/glass-login/colors.conf "$THEME/theme.conf.user"

# ===== Папка для цветов и картинки =====
mkdir -p "$DATA"
chmod 755 "$DATA"
if [ -z "$ROOT" ]; then
    chown "$OWNER" "$DATA"
fi

# ===== Включить тему =====
mkdir -p "$(dirname "$CONF")"
if [ -f "$CONF.before-glass" ]; then
    # так делала первая версия этого скрипта — уносим копию из sddm.conf.d
    if [ -f "$KEPT" ]; then
        rm "$CONF.before-glass"
    else
        mv "$CONF.before-glass" "$KEPT"
    fi
fi
if [ -f "$CONF" ] && [ ! -f "$KEPT" ]; then
    cp -p "$CONF" "$KEPT"
fi
if grep -q '^Current=' "$CONF" 2>/dev/null; then
    sed -i 's/^Current=.*/Current=glass/' "$CONF"
else
    cp "$REPO/sddm/theme.conf" "$CONF"
fi

# ===== Первые цвета и картинка =====
if [ -z "$ROOT" ]; then
    sudo -H -u "$OWNER" "$REPO/theme/theme.py" apply --no-reload || true
fi

echo "Готово. Новый экран входа будет виден после выхода из сессии."
