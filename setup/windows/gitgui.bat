@echo off
rem GitGui windows menu launcher. Double-click to open the menu (install / run / stop).
chcp 65001 >nul
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0gitgui_win.ps1" %*
