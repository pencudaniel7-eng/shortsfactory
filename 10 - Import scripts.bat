@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Imports scripts from a PDF or a text file and makes one project
echo out of each. The format is in Guide\5 - SCRIPT FORMAT.txt
echo.
echo 18 ready-made scripts to try: Scripts\18 READY SCRIPTS.txt
echo.
set ARG=
set /p ARG=Drag the file here and press Enter: 
call "%~dp0_run.bat" tools _scripts\import_scripts.py %ARG%
echo.
pause
