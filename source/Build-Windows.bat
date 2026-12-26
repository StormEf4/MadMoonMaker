@echo off
title Majora's Mask mod kit - ROM builder
rem Double-click this file to build the modded ROM. See README.md for details.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\windows\build.ps1"
echo.
pause
