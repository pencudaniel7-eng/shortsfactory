@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Cuts the pauses out of the voice and rebuilds the subtitles.
echo The original is kept - --undo brings it back at any time.
echo.
set ARG=
set /p ARG=Project number: 
call "%~dp0_run.bat" voice _scripts\tighten_voice.py %ARG%
echo.
pause
