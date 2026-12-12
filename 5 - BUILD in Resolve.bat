@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Builds the whole edit in DaVinci Resolve.
echo.
echo RESOLVE HAS TO BE OPEN.
echo.
echo Every build makes a NEW project. It never touches the one you have
echo open. Find it in File ^> Project Manager.
echo.
set ARG=
set /p ARG=Project number (Enter = the active one): 
call "%~dp0_run.bat" resolve _scripts\factory.py build %ARG%
echo.
pause
