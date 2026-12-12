@echo off
chcp 65001 >nul
cd /d "%~dp0"
setlocal enabledelayedexpansion

echo.
echo  ================================================================
echo    SHORTSFACTORY - SETUP
echo  ================================================================
echo.
echo    This installs everything the factory needs:
echo.
echo      Python          the engine runs on it
echo      ffmpeg          audio and video work
echo      two packages    drawing screens, transcription
echo.
echo    It does NOT install DaVinci Resolve. Get that from
echo    blackmagicdesign.com yourself - it is a big download and you
echo    probably want to choose where it goes.
echo.
echo    Windows may ask permission during installs. That is winget,
echo    Microsoft's own installer.
echo.
pause

rem ---------------------------------------------------------------- winget
where winget >nul 2>&1
if errorlevel 1 (
  echo.
  echo    winget is not on this machine.
  echo.
  echo    It normally comes with Windows 10 and 11 as "App Installer".
  echo    Install it from the Microsoft Store, then run SETUP again.
  echo.
  echo    Or do it by hand - Guide\1 - INSTALL.md has every step.
  echo.
  pause
  exit /b 1
)

rem ---------------------------------------------------------------- python
echo.
echo  ---------------------------------------------------------------
echo    PYTHON
echo  ---------------------------------------------------------------
echo.

set "PY="
call :findpython
if defined PY (
  echo    Found: !PY!
) else (
  echo    No Python found. Installing one...
  echo.
  winget install --id Python.Python.3.13 --source winget --accept-package-agreements --accept-source-agreements
  echo.
  call :findpython
  if not defined PY (
    echo.
    echo    Installed, but I cannot see it from this window yet.
    echo    Close this window, open the folder again, and run SETUP once more.
    echo.
    pause
    exit /b 1
  )
  echo    Found: !PY!
)

rem  No version rule here on purpose. Which Python can drive Resolve
rem  depends on the Resolve installed - 3.13 works on 19 and crashes on
rem  21, 3.14 the other way round - so paths.py measures it at run time
rem  by loading the dll for real. Anything 3.10 or newer bootstraps.

rem ---------------------------------------------------------------- ffmpeg
echo.
echo  ---------------------------------------------------------------
echo    FFMPEG
echo  ---------------------------------------------------------------
echo.

where ffmpeg >nul 2>&1
if errorlevel 1 (
  dir /b /s "%LOCALAPPDATA%\Microsoft\WinGet\Packages\*ffmpeg.exe" >nul 2>&1
  if errorlevel 1 (
    echo    Not found. Installing...
    echo.
    winget install --id Gyan.FFmpeg --source winget --accept-package-agreements --accept-source-agreements
  ) else (
    echo    Already installed.
  )
) else (
  echo    Already installed.
)

rem ------------------------------------------------------------- packages
echo.
echo  ---------------------------------------------------------------
echo    PACKAGES
echo  ---------------------------------------------------------------

"!PY!" "_scripts\setup.py"

echo.
pause
exit /b 0

rem ---------------------------------------------------------------- helper
:findpython
rem  Look where winget and python.org actually put things, newest first.
rem  Every version here is fine to bootstrap with; the one that talks to
rem  Resolve is chosen later, by trying it for real.

rem  Ask the py launcher first. It is the only thing that knows about every
rem  layout Python has used, including installs in odd places and portable
rem  copies that were registered. Guessing at folders misses those.
for %%v in (3.14 3.13 3.12 3.11 3.10) do (
  if not defined PY (
    for /f "delims=" %%p in ('py -%%v -c "import sys;print(sys.executable)" 2^>nul') do (
      if not defined PY (
        set "PY=%%p"
      )
    )
  )
)

rem  Then the folders. Note pythoncore-*: that is where a current install
rem  actually lands, and it is NOT the old Programs\Python\PythonXYZ path
rem  everybody still writes in guides - including, until this was found, mine.
for %%v in (314 313 312 311 310) do (
  for %%p in (
    "%LOCALAPPDATA%\Programs\Python\Python%%v\python.exe"
    "C:\Python%%v\python.exe"
    "%ProgramFiles%\Python%%v\python.exe"
  ) do (
    if not defined PY if exist %%p (
      set "PY=%%~p"
    )
  )
)
for %%v in (3.14 3.13 3.12 3.11 3.10) do (
  if not defined PY if exist "%LOCALAPPDATA%\Python\pythoncore-%%v-64\python.exe" (
    set "PY=%LOCALAPPDATA%\Python\pythoncore-%%v-64\python.exe"
  )
)

if not defined PY (
  for /f "delims=" %%p in ('where python 2^>nul') do if not defined PY set "PY=%%p"
)
exit /b 0
