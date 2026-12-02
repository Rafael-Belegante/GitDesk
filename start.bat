@echo off
cd /d "%~dp0"
rem Usa o "python" do PATH; se nao houver, tenta o inicializador "py" do python.org.
set "PY=python"
where python >nul 2>nul || set "PY=py -3"
%PY% gitdesk.py
if errorlevel 1 (
    echo.
    echo Nao foi possivel iniciar. Verifique se o Python 3.8+ esta instalado.
    pause
)
