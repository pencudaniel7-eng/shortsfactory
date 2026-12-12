@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Collects renders into _render and clears out the rubbish.
echo.
echo   Enter          = move renders, clean what is safe
echo   --dry          = show what it would do
echo   --deep         = also delete working files from _out
echo.
echo CAREFUL with --deep: Resolve projects already built point at
echo _voce.wav and _tint.mp4. After deleting they show as offline
echo until you rebuild with button 5.
echo.
set ARG=
set /p ARG=Your choice: 
call "%~dp0_run.bat" resolve _scripts\tidy.py %ARG%
echo.
pause
