@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

call "%~dp0_common.bat"

where docker >nul 2>&1
if errorlevel 1 (
  echo ERROR: Docker не найден.
  exit /b 1
)

docker rm -f %REPORT_CONTAINER% >nul 2>&1

echo Запуск отчёта: http://127.0.0.1:%REPORT_PORT%/

if exist "%ROOT%\.env" (
  docker run -d --name %REPORT_CONTAINER% ^
    --env-file "%ROOT%\.env" ^
    -e POSTGRES_HOST=%DOCKER_DB_HOST% ^
    -e POSTGRES_PORT=%POSTGRES_PORT% ^
    -e REPORT_HOST=0.0.0.0 ^
    -e REPORT_PORT=8765 ^
    -p %REPORT_PORT%:8765 ^
    %IMAGE%
) else (
  docker run -d --name %REPORT_CONTAINER% ^
    -e POSTGRES_HOST=%DOCKER_DB_HOST% ^
    -e POSTGRES_PORT=%POSTGRES_PORT% ^
    -e POSTGRES_DB=%POSTGRES_DB% ^
    -e POSTGRES_USER=%POSTGRES_USER% ^
    -e POSTGRES_PASSWORD=%POSTGRES_PASSWORD% ^
    -e REPORT_HOST=0.0.0.0 ^
    -e REPORT_PORT=8765 ^
    -p %REPORT_PORT%:8765 ^
    %IMAGE%
)

if errorlevel 1 exit /b 1

echo OK: http://127.0.0.1:%REPORT_PORT%/
exit /b 0
