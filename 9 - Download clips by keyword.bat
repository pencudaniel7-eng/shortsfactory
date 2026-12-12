@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Downloads vertical b-roll from Pexels, on the words YOU type.
echo Needs a free key, put in _library\pexels_key.txt
echo.
echo   1 to 5 words, separated by commas:
echo     mall
echo     gym, running, treadmill
echo.
echo Each word is its own search. It asks how many clips per word,
echo then tags them so the next build can use them.
echo.
call "%~dp0_run.bat" tools _scripts\get_clips_by_keyword.py
echo.
pause
