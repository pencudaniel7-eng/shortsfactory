@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Brings background music into the shared library.
echo Downloaded once, then used by every project after that.
echo.
call "%~dp0_run.bat" tools _scripts\get_music.py
echo.
pause
