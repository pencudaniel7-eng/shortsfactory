@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Writes the edit as a file Resolve can import, instead of building
echo it inside Resolve.
echo.
echo USE THIS IF YOU ARE ON THE FREE EDITION. From Resolve 19.1
echo external scripting is Studio-only, so button 5 cannot work. This
echo route does not touch scripting at all.
echo.
echo   5        one project
echo   Enter    every project that has a shot list
echo   --list   which projects are ready
echo.
echo Then in Resolve:  File ^> Import ^> Timeline...
echo and pick ^<project^>\_out\timeline.fcpxml
echo.
echo WHAT COMES ACROSS   b-roll cut to the voice, the voice, the music
echo WHAT DOES NOT       the grade, the tint, the hook card
echo.
echo Subtitles import separately: File ^> Import ^> Subtitle, and pick
echo the .srt from 04_srt.
echo.
set ARG=
set /p ARG=Project number (Enter = all): 
call "%~dp0_run.bat" tools _scripts\export_timeline.py %ARG%
echo.
pause
