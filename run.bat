@echo off
rem Start AquaAlert on Windows. Double-click this file; press Ctrl+C or close the window to stop.
cd /d "%~dp0"
where python >nul 2>nul
if %errorlevel%==0 (python run.py %*) else (py run.py %*)
pause
