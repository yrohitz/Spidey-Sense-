@echo off
setlocal
cd /d "%~dp0"
echo Optional local multilingual voice setup.
echo This installs packages in a private app environment and downloads a local model.
echo No microphone recording occurs during setup.
choice /C YN /N /M "Continue with internet download? [Y/N] "
if errorlevel 2 exit /b 0
if exist ".voice-venv\Scripts\python.exe" goto install
where py >nul 2>nul
if errorlevel 1 goto fallback
py -3.12 -c "import sys; print(sys.version)" >nul 2>nul
if not errorlevel 1 (
  py -3.12 -m venv ".voice-venv"
  goto install
)
py -3.11 -c "import sys; print(sys.version)" >nul 2>nul
if not errorlevel 1 (
  py -3.11 -m venv ".voice-venv"
  goto install
)
py -3.10 -c "import sys; print(sys.version)" >nul 2>nul
if not errorlevel 1 (
  py -3.10 -m venv ".voice-venv"
  goto install
)
:fallback
python -c "import sys; assert (3,10) <= sys.version_info[:2] <= (3,12)" >nul 2>nul
if errorlevel 1 (
  echo Voice setup requires Python 3.10, 3.11 or 3.12, 64-bit.
  echo Normal reminders still work without the optional voice model.
  pause
  exit /b 1
)
python -m venv ".voice-venv"
:install
if not exist ".voice-venv\Scripts\python.exe" goto fail
".voice-venv\Scripts\python.exe" -m pip install "faster-whisper>=1.1,<2" "sounddevice>=0.5,<1" "numpy>=1.26,<3"
if errorlevel 1 goto fail
".voice-venv\Scripts\python.exe" "%~dp0voice_input.py" --setup
if errorlevel 1 goto fail
echo Voice setup complete. Close and reopen Start-Hero-Reminders.bat.
pause
exit /b 0
:fail
echo Voice setup couldn't finish. Check your Python version and internet connection.
echo Standard reminders and Windows voice typing still work.
pause
exit /b 1
