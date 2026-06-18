@echo off
chcp 65001 >nul
setlocal

cd /d "%~dp0..\..\.."

echo OpenProject load -^> load_open_project_py.zip (incremental if archive exists)...
echo.

where py >nul 2>&1
if %errorlevel% equ 0 (
    py -3 "%~dp0load.py" %*
) else (
    python "%~dp0load.py" %*
)

if errorlevel 1 (
    echo.
    echo ERROR: load failed.
    pause
    exit /b 1
)

echo.
echo Done.
pause
exit /b 0
