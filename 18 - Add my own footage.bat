@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Brings clips you filmed yourself into the factory.
echo.
echo Drop them in the folder on your Desktop:
echo   ShortsFactory - my clips
echo and press Enter here. The first run makes the folder.
echo.
echo   Enter        = take everything from the Desktop folder
echo   --list       = show what it would do, copy nothing
echo   --broll      = treat them as normal b-roll, not screens
echo   --move       = move the files instead of copying
echo   --no-frame   = leave a 16:9 clip exactly as it is
echo   a path       = one file or one folder
echo.
echo Landscape footage goes into a 4:3 panel over a blurred copy of
echo itself. HEVC and variable framerate are re-encoded - otherwise
echo Resolve drifts them slowly out of sync with the voice.
echo.
echo The file name matters: the build takes the words it matches
echo against your script straight out of it.
echo.
set ARG=
set /p ARG=Your choice: 
call "%~dp0_run.bat" tools _scripts\import_my_clips.py %ARG%
echo.
pause
