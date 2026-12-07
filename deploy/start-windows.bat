@echo off
chcp 65001 >nul
rem Debris Globe: обновить данные (если старше 20 ч) и открыть глобус.
rem Нужен Python 3 с python.org (при установке отметьте "Add python.exe to PATH").
cd /d "%~dp0.."
echo Проверяю свежесть данных GCAT...
python deploy\update_data.py --if-older 20 >> update.log 2>&1
if errorlevel 1 echo Обновить данные не удалось (нет интернета?) - показываю прежние. Подробности в update.log
cd site
start "" http://localhost:8765
echo Глобус открыт в браузере: http://localhost:8765  (закройте это окно, чтобы остановить)
python -m http.server 8765
