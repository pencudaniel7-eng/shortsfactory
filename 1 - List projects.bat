@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Every project and what it has: script, voice, subtitles, build.
echo.
call "%~dp0_run.bat" resolve _scripts\factory.py list
echo.
pause
