@echo off
chcp 65001 >nul
rem Ежедневное автообновление в 09:00 через Планировщик заданий Windows (запустить один раз).
rem Если компьютер в 09:00 выключен, задача выполнится при следующем включении.
cd /d "%~dp0.."
schtasks /Create /F /SC DAILY /ST 09:00 /TN "DebrisGlobe Update" /TR "cmd /c cd /d \"%CD%\" && python deploy\update_data.py >> update.log 2>&1"
powershell -NoProfile -Command "$t=Get-ScheduledTask -TaskName 'DebrisGlobe Update'; $t.Settings.StartWhenAvailable=$true; Set-ScheduledTask -InputObject $t | Out-Null"
echo Готово. Проверить: schtasks /Query /TN "DebrisGlobe Update"
pause
