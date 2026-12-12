@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Browse the voices on your account, hear them, pick one.
echo.
echo   Enter            = list every voice
echo   --search female  = only voices matching a word
echo   --try Rachel     = generate a sample of one voice
echo   --try-all        = a sample of every premade voice
echo   --use Rachel     = make it the default for new builds
echo   --models         = which models exist and what they cost
echo.
echo Samples land in _library\tts\_samples. They cost a few credits
echo each, and it tells you the total before spending anything.
echo.
set ARG=
set /p ARG=Your choice: 
call "%~dp0_run.bat" tools _scripts\voices.py %ARG%
echo.
pause
