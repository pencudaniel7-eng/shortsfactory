@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Generates the voice and the subtitles for projects that have a
echo script. Needs your key in _library\elevenlabs_key.txt
echo.
echo   Enter       = every project without a voice
echo   a number    = that project only
echo   all --dry   = show what it would cost, generate nothing
echo.
echo It shows the cost and asks BEFORE spending any credits.
echo.
set ARG=
set /p ARG=Your choice: 
call "%~dp0_run.bat" voice _scripts\make_voice.py %ARG%
echo.
pause
