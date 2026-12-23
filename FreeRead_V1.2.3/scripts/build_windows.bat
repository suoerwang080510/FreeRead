@echo off
setlocal
cd /d "%~dp0\.."
if not exist "assets\models\model\model.bin" (
    echo Missing prepared offline model
    exit /b 1
)
python -m PyInstaller --noconfirm --clean --onedir --windowed --name FreeRead ^
 --paths . --add-data "frontend;frontend" --add-data "assets;assets" ^
 --collect-all ctranslate2 --collect-all sentencepiece ^
 --collect-all uvicorn --collect-all fastapi --collect-all starlette ^
 --collect-all docx --collect-all pypdf --collect-all multipart ^
 --copy-metadata ctranslate2 --copy-metadata sentencepiece ^
 --exclude-module torch --exclude-module stanza --exclude-module argostranslate ^
 launch.py
if errorlevel 1 exit /b 1
xcopy /e /i /y extension dist\FreeRead\extension >nul
if errorlevel 1 exit /b 1
copy /y README.md dist\FreeRead\README.md >nul
copy /y THIRD_PARTY.md dist\FreeRead\THIRD_PARTY.md >nul
exit /b 0
