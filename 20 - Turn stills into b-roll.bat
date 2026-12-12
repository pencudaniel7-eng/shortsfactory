@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Turns still images into moving b-roll.
echo.
echo Drop images into ^<project^>\05_images - AI-generated stills,
echo product shots, photographs.
echo.
echo   5                every image in project 5
echo   5 --motion left  in, out, left, right, up or down
echo   5 --fit cover    always fill the frame
echo   5 --seconds 3    how long each clip lasts
echo   5 --force        redo clips already made
echo   --list           which projects have images
echo.
echo The moves rotate from image to image and ease in and out.
echo Vertical images fill the frame; wide ones sit over a blur.
echo.
set ARG=
set /p ARG=Project number and options: 
call "%~dp0_run.bat" tools _scripts\make_broll_images.py %ARG%
echo.
pause
