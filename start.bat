@echo off
cd /d "%~dp0"
python gitdesk.py
if errorlevel 1 (
    echo.
    echo Nao foi possivel iniciar. Verifique se o Python esta instalado.
    pause
)
