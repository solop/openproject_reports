@echo off
chcp 65001 >nul
cd /d "%~dp0"
call "%~dp0_common.bat"
docker rm -f %REPORT_CONTAINER% >nul 2>&1
echo Report stopped.
exit /b 0
