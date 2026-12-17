@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Instale as dependencias: .venv\Scripts\python.exe -m pip install -r requirements.txt
  exit /b 1
)
echo Gerando GestorAiFace.exe...
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean desktop.spec
if errorlevel 1 (
  echo Falha ao gerar o executavel.
  exit /b 1
)
echo.
echo Pronto: %CD%\dist\GestorAiFace.exe
