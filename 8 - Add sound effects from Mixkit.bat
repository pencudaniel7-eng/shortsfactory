@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Downloads free sound effects from Mixkit into the shared library.
echo Whooshes, clicks, impacts - what puts an accent on a cut.
echo.
call "%~dp0_run.bat" tools _scripts\get_mixkit_sfx.py
echo.
pause
