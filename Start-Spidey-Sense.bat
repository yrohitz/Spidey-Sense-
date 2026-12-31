@echo off
setlocal
cd /d "%~dp0"
if exist ".voice-venv\Scripts\python.exe" (
  ".voice-venv\Scripts\python.exe" "%~dp0hero_reminders.py"
  goto end
)
where py >nul 2>nul
if not errorlevel 1 (
  py -3 "%~dp0hero_reminders.py"
) else (
  python "%~dp0hero_reminders.py"
)
:end
if errorlevel 1 (
  echo Could not start. Install Python 3 for Windows with Tcl/Tk, then try again.
  pause
)
