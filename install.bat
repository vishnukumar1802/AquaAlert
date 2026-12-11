@echo off
rem One-time setup for AquaAlert on Windows. Double-click this file.
cd /d "%~dp0"
where python >nul 2>nul
if %errorlevel%==0 (python install.py) else (py install.py)
echo.
pause
