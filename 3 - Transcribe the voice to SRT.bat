@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Local transcription with faster-whisper. Costs nothing.
echo The first run downloads the model, about 1.5 GB, once.
echo.
echo Use this when you brought your OWN voice file. A voice made with
echo button 11 or 14 has already been transcribed.
echo.
set ARG=
set /p ARG=Project number (Enter = the active one): 
call "%~dp0_run.bat" voice _scripts\make_srt.py %ARG%
echo.
pause
