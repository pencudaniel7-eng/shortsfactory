@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Looks at what the project has and what it is missing, then writes
echo the shot list. Builds nothing - safe to run before every build.
echo.
set ARG=
set /p ARG=Project number (Enter = the active one): 
call "%~dp0_run.bat" resolve _scripts\factory.py scan %ARG%
echo.
pause
