@echo off
rem Instalador do GR7 Presence: o trabalho fica no tools\instalar.ps1.
cd /d "%~dp0"
title GR7 Presence - instalacao
rem Aberto de dentro do zip, o Windows extrai so este arquivo para uma pasta temporaria.
if not exist "%~dp0tools\instalar.ps1" (
    echo.
    echo   Extraia o zip inteiro antes: botao direito no .zip, "Extrair tudo...", e rode o
    echo   instalar.bat da pasta extraida.
    echo.
    pause
    exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\instalar.ps1" %*
if /i "%~1"=="-Teste" exit /b %errorlevel%
echo.
pause
