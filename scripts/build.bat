@echo off
setlocal
cd /d "%~dp0.."
if not exist src\nodebench\mihomo.exe (
    echo Run python scripts/get_mihomo.py first.
    exit /b 1
)
python -m PyInstaller --noconfirm --onefile --windowed --name NodeBench ^
  --icon src/nodebench/assets/logo.ico ^
  --add-binary "src/nodebench/mihomo.exe;nodebench" ^
  --add-data "src/nodebench/assets;nodebench/assets" src/main.py
exit /b %errorlevel%
