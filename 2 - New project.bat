@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Makes an empty project folder with every subfolder in place.
echo.
echo After this, put your text in ^<project^>\01_voice\text.txt
echo.
set ARG=
set /p ARG=Name for the new project: 
call "%~dp0_run.bat" resolve _scripts\factory.py new %ARG%
echo.
pause
