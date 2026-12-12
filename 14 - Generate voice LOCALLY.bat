@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Generates the voice for free - no key, no credits, no account.
echo Run it a hundred times and it costs nothing.
echo.
echo   Enter        = every project without a voice
echo   a number     = that project only
echo   20 --force   = redo a voice that already exists
echo   --voices     = which voices are available
echo   --engine X   = an offline engine instead: kokoro or piper
echo.
echo The engine is chosen in _library\voice_local.json
echo.
set ARG=
set /p ARG=Your choice: 
call "%~dp0_run.bat" voice _scripts\make_voice_local.py %ARG%
echo.
pause
