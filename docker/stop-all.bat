@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

call "%~dp0_common.bat"

echo Остановка контейнеров приложения...
docker stop %REPORT_CONTAINER% %POSTGRES_CONTAINER% >nul 2>&1
docker rm %REPORT_CONTAINER% %POSTGRES_CONTAINER% >nul 2>&1

for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":8765.*LISTENING"') do (
  echo Остановка процесса на порту 8765 (PID %%p)...
  taskkill /PID %%p /F >nul 2>&1
)

echo Готово.
exit /b 0
