@echo off
setlocal
cd /d "%~dp0\.."
if not exist ".venv\Scripts\python.exe" (
 echo Run scripts\install_windows.bat first.
 pause
 exit /b 1
)
".venv\Scripts\python.exe" -m pip install "pyinstaller>=6,<7"
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onedir --name FreeRead --add-data "frontend;frontend" --collect-all argostranslate --collect-all ctranslate2 --collect-all sentencepiece --collect-all uvicorn --collect-all fastapi --collect-all starlette --collect-all docx --collect-all pypdf --collect-all multipart --copy-metadata argostranslate launch.py
if errorlevel 1 goto fail
xcopy /e /i /y extension dist\FreeRead\extension >nul
copy /y README.md dist\FreeRead\README.md >nul
copy /y THIRD_PARTY.md dist\FreeRead\THIRD_PARTY.md >nul
".venv\Scripts\python.exe" scripts\license_inventory.py dist\FreeRead\licenses
if errorlevel 1 goto fail
echo Portable bundle built at dist\FreeRead. Test on clean Windows before distribution.
echo To create Setup.exe, install Inno Setup 6 and compile packaging\FreeRead.iss
pause
exit /b 0
:fail
echo Build failed. Check the output.
pause
exit /b 1
