@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Rebuilds the subtitles into shorter phrases. No credits.
echo Two words on screen get read; seven do not.
echo.
set ARG=
set /p ARG=Words per caption (Enter = 2): 
call "%~dp0_run.bat" voice _scripts\resplit_phrases.py %ARG%
echo.
pause
