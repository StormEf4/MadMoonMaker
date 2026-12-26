@echo off
title Majora's Mask mod - patcher
rem Double-click this file to make the game: it runs mm-mod-patcher.py on this folder (the .bps and your three ROMs).
rem It needs Python 3.9 or newer (python.org); without Python, open mm-mod-patcher.html in your browser instead.
rem (tools/templates/patcher/Patch-Windows.bat in the mod's repository; see HOW-TO-PATCH.txt)
cd /d "%~dp0"
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>nul && goto use_py
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>nul && goto use_python
echo.
echo Python 3.9 or newer isn't installed. Either install it from https://www.python.org/downloads/
echo (tick "Add python.exe to PATH") and double-click this file again, or open mm-mod-patcher.html
echo in your web browser, which needs nothing installed.
echo.
pause
exit /b 1

:use_py
py -3 mm-mod-patcher.py %*
goto finish

:use_python
python mm-mod-patcher.py %*

:finish
if errorlevel 1 goto failed
echo.
echo Done: open mm-mod.z64 in your emulator.
pause
exit /b 0

:failed
echo.
echo The patcher stopped: see the message above (HOW-TO-PATCH.txt says what each one means).
pause
exit /b 1
