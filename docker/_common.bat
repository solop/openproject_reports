@echo off
rem Общие переменные и загрузка .env для docker/*.bat
set "DOCKER_DIR=%~dp0"
for %%I in ("%DOCKER_DIR%..") do set "ROOT=%%~fI"

set "IMAGE=gvc-report"
set "POSTGRES_CONTAINER=gvc-postgres"
set "REPORT_CONTAINER=gvc-report"
set "PG_VOLUME=gvc_pgdata"
set "ETL_VOLUME=gvc_etl_data"
set "DOCKER_DB_HOST=host.docker.internal"

if not defined POSTGRES_DB set "POSTGRES_DB=gvc"
if not defined POSTGRES_USER set "POSTGRES_USER=gvc"
if not defined POSTGRES_PASSWORD set "POSTGRES_PASSWORD=gvc"
if not defined POSTGRES_PORT set "POSTGRES_PORT=5432"
if not defined REPORT_PORT set "REPORT_PORT=8765"

if exist "%ROOT%\.env" (
  for /f "usebackq eol=# tokens=1,* delims==" %%a in ("%ROOT%\.env") do (
    if not "%%a"=="" if not "%%b"=="" set "%%a=%%b"
  )
)
