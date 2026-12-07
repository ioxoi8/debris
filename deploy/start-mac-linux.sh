#!/bin/sh
# Debris Globe: обновить данные (если старше 20 ч) и открыть глобус.  Запуск: sh deploy/start-mac-linux.sh
cd "$(dirname "$0")/.." || exit 1
echo "Проверяю свежесть данных GCAT..."
python3 deploy/update_data.py --if-older 20 >> update.log 2>&1 || echo "Обновить не удалось (нет интернета?) — показываю прежние данные. См. update.log"
cd site || exit 1
( sleep 1; (open http://localhost:8765 2>/dev/null || xdg-open http://localhost:8765 2>/dev/null) ) &
echo "Глобус: http://localhost:8765  (Ctrl+C — остановить)"
python3 -m http.server 8765
