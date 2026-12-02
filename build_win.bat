@echo off
setlocal enabledelayedexpansion

cd /d "%~dp0"

where python >nul 2>&1
if errorlevel 1 (
    echo HATA: Python 3.11+ bulunamadi. Lutfen https://www.python.org adresinden Python kurun.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo Sanal ortam olusturuluyor...
    python -m venv .venv
    if errorlevel 1 exit /b 1
)

echo Bagimliliklar yukleniyor...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 exit /b 1

echo Windows .exe derleniyor...
".venv\Scripts\pyinstaller.exe" ^
  --noconfirm ^
  --clean ^
  --windowed ^
  --onefile ^
  --name "Epson Ped Reset" ^
  --paths "src" ^
  --paths "vendor" ^
  --add-data "data\models.pickle;data" ^
  --add-data "vendor;vendor" ^
  --collect-all epson_usb ^
  --collect-all libusb_package ^
  "src\app.py"
if errorlevel 1 exit /b 1

echo Smoke test calistiriliyor...
"dist\Epson Ped Reset.exe" --smoke-test
if errorlevel 1 exit /b 1

echo.
echo Derleme basarili: %~dp0dist\Epson Ped Reset.exe
pause
