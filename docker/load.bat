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

echo load: OpenProject -^> %ROOT%\load_open_project_py.zip

docker run --rm ^
  --env-file "%ROOT%\.env" ^
  -v "%ROOT%:/project" ^
  -e OP_ZIP_PATH=/project/load_open_project_py.zip ^
  %IMAGE% python -m etl.load %*

exit /b %errorlevel%
