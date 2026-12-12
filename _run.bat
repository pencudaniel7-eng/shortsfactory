@echo off
rem  The launcher. Every button goes through here.
rem
rem  Its only job is to find SOME Python - any Python - and hand off to
rem  _scripts\launch.py, which knows how to choose the right interpreter
rem  for each job.
rem
rem  To force a particular Python, set it here:
rem      set "SHORTSFACTORY_PYTHON=C:\Python314\python.exe"

setlocal
cd /d "%~dp0"

set "PY="
if defined SHORTSFACTORY_PYTHON if exist "%SHORTSFACTORY_PYTHON%" set "PY=%SHORTSFACTORY_PYTHON%"
if not defined PY if exist "_library\python.txt" for /f "usebackq delims=" %%p in ("_library\python.txt") do if exist "%%p" set "PY=%%p"
if not defined PY where py >nul 2>&1 && set "PY=py"
if not defined PY where python >nul 2>&1 && set "PY=python"

if not defined PY (
  echo.
  echo   No Python found on this computer.
  echo.
  echo   Install Python from python.org and tick
  echo   "Add python.exe to PATH" during setup.
  echo.
  echo   If you already have it but it is not on PATH, write the full
  echo   path to python.exe in the file _library\python.txt
  echo.
  pause
  exit /b 1
)

"%PY%" "_scripts\launch.py" %*
endlocal
