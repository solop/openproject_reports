@echo off
chcp 65001 >nul
cd /d "%~dp0"
call "%~dp0_common.bat"

where docker >nul 2>&1
if errorlevel 1 (
  echo ERROR: Docker не найден.
  exit /b 1
)

echo Flyway migrate -^> %DOCKER_DB_HOST%:%POSTGRES_PORT%/%POSTGRES_DB% ...
docker run --rm ^
  -v "%ROOT%/backend/db/migration:/flyway/sql" ^
  -e FLYWAY_URL=jdbc:postgresql://%DOCKER_DB_HOST%:%POSTGRES_PORT%/%POSTGRES_DB% ^
  -e FLYWAY_USER=%POSTGRES_USER% ^
  -e FLYWAY_PASSWORD=%POSTGRES_PASSWORD% ^
  -e FLYWAY_SCHEMAS=source,nsi,report ^
  -e FLYWAY_LOCATIONS=filesystem:/flyway/sql ^
  -e FLYWAY_BASELINE_ON_MIGRATE=true ^
  flyway/flyway:10 migrate

if errorlevel 1 (
  echo ERROR: Flyway migrate failed.
  exit /b 1
)

echo Migrations applied.
exit /b 0
