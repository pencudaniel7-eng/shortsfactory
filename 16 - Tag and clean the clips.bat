@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Tags the clips in the pool and removes what does not belong.
echo.
echo   Enter            = tag whatever is new
echo   --all            = redo every tag
echo   --clean --dry    = show what it would take out
echo   --clean          = move the odd ones to Clips\_aside
echo.
echo Tags are what the build uses to put the right clip under the
echo right line. The vocabulary is tuned in
echo _library\footage_vocab.json
echo.
set ARG=
set /p ARG=Your choice: 
call "%~dp0_run.bat" tools _scripts\tag_clips.py %ARG%
echo.
pause
