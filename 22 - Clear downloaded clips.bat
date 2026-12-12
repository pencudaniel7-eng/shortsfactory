@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Deletes everything downloaded from Pexels, so you can start a
echo new subject with a clean pool.
echo.
echo   KEPT: the screen recordings, your own footage and every
echo         project. Only the downloaded clips go.
echo.
echo   Enter   = show what would go, delete nothing
echo   d       = delete, after one confirmation
echo.
set ARG=
set /p ARG=Your choice: 
call "%~dp0_run.bat" tools _scripts\clear_clips.py %ARG%
echo.
pause
