@echo off
chcp 65001 >nul
cd /d "%~dp0"
call "%~dp0_common.bat"
where docker >nul 2>&1 || (echo ERROR: Docker не найден. & exit /b 1)
echo Building image %IMAGE%...
docker build -t %IMAGE% "%ROOT%"
exit /b %errorlevel%
