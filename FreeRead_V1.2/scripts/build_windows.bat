@echo off
setlocal
cd /d "%~dp0\.."
if not exist "assets\models\*.argosmodel" (
  echo Missing bundled Argos model. Run prepare_offline_model.py first.
  exit /b 1
)
python -m PyInstaller --noconfirm --clean --onedir --name FreeRead ^
 --add-data "frontend;frontend" --add-data "assets;assets" ^
 --collect-all argostranslate --collect-all ctranslate2 --collect-all sentencepiece ^
 --collect-all uvicorn --collect-all fastapi --collect-all starlette ^
 --collect-all docx --collect-all pypdf --collect-all multipart ^
 --copy-metadata argostranslate launch.py
if errorlevel 1 exit /b 1
if exist extension xcopy /e /i /y extension dist\FreeRead\extension >nul
copy /y README.md dist\FreeRead\README.md >nul
exit /b 0
