#!/bin/bash
# Лаунчер: слева текущие обои, справа поиск по приложениям.
# Стиль с цветами и картинкой пишет theme.py при смене обоев.

# повторное нажатие закрывает
if pgrep -x wofi > /dev/null; then
    pkill -x wofi
    exit 0
fi

STYLE="$HOME/.config/wofi/style-dynamic.css"
[ -f "$STYLE" ] || STYLE="$HOME/.config/wofi/style.css"

wofi --show drun --style "$STYLE"
