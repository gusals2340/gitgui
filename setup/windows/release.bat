@echo off
rem GitGui release. Double-click: enter new version, commit, tag, push. GitHub builds and publishes.
call "%~dp0gitgui.bat" -Release
