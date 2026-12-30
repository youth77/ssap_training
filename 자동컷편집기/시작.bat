@echo off
setlocal
title AutoCut
cd /d "%~dp0program"
set "APPHOME=%LOCALAPPDATA%\AutoCut"
set "UV_PROJECT_ENVIRONMENT=%APPHOME%\venv"
set "UV_PYTHON_INSTALL_DIR=%APPHOME%\python"
set "UV_CACHE_DIR=%APPHOME%\cache"
set "UV_LINK_MODE=copy"
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "UVEXE=%APPHOME%\uv\uv.exe"
if exist "%UVEXE%" goto run
echo First run: installing. This takes a few minutes.
set "UV_INSTALL_DIR=%APPHOME%\uv"
set "UV_NO_MODIFY_PATH=1"
powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol='Tls12'; irm https://astral.sh/uv/install.ps1 | iex"
if not exist "%UVEXE%" goto fail
:run
chcp 65001 >nul
"%UVEXE%" run --frozen --python 3.12 --managed-python app.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo.
echo Something went wrong. Please take a photo of this window and send it to Claude.
pause
