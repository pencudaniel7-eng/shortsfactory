@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Checks the install: Python, ffmpeg, Resolve, fonts, libraries.
echo The first thing to press when something does not work.
echo.
call "%~dp0_run.bat" resolve _scripts\factory.py doctor
echo.
pause
