@echo off
chcp 65001 >nul
cd /d "%~dp0"
call "%~dp0_common.bat"

where docker >nul 2>&1
if errorlevel 1 (
  echo ERROR: Docker не найден.
  exit /b 1
)

if not exist "%ROOT%\.env" (
  echo ERROR: Создайте .env из .env.example
  exit /b 1
)

set "ZIP_PATH=%ROOT%\load_open_project_py.zip"
set "ZIP_IN_CONTAINER=/project/load_open_project_py.zip"

if not exist "%ZIP_PATH%" (
  echo ERROR: Не найден %ZIP_PATH%
  echo Положите load_open_project_py.zip в корень проекта.
  exit /b 1
)

echo load_source: %ZIP_PATH%
docker run --rm ^
  --env-file "%ROOT%\.env" ^
  -e POSTGRES_HOST=%DOCKER_DB_HOST% ^
  -e POSTGRES_PORT=%POSTGRES_PORT% ^
  -v "%ROOT%:/project:ro" ^
  -e OP_ZIP_PATH=%ZIP_IN_CONTAINER% ^
  %IMAGE% python -m etl.load_source %ZIP_IN_CONTAINER% %*

exit /b %errorlevel%
