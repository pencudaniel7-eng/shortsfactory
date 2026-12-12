@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Draws screen b-roll for any kind of content: chats, checklists,
echo stats, notifications, search results, tables and more.
echo.
echo   Enter        = make whatever is missing
echo   --all        = redo all of them
echo   --list       = which scenes exist
echo   shop_orders  = just that one scene
echo.
echo Scenes are edited in _library\screen_scenes.json - plain text,
echo no code. Change a name, a number or a message, then redraw.
echo.
echo 73 are already made, in Clips\screen_recordings.
echo.
set ARG=
set /p ARG=Your choice: 
call "%~dp0_run.bat" tools _scripts\make_screens.py %ARG%
echo.
pause
