@echo off
setlocal
cd /d "%~dp0\.."
echo FreeRead - install dependencies
where py >nul 2>nul
if errorlevel 1 goto missing
py -3.11 -m venv .venv
if errorlevel 1 goto missing
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
echo Install complete. Run scripts\start_windows.bat.
pause
exit /b 0
:missing
echo Please install Python 3.11 x64 from https://www.python.org/downloads/ (include py launcher).
pause
exit /b 1
:fail
echo Setup failed. Check network and error output, then retry.
pause
exit /b 1
