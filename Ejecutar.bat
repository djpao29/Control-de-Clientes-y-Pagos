@echo off
chcp 65001 >nul
title Control de Clientes y Pagos

:: Ir a la carpeta del proyecto
cd /d "%~dp0"

:: Comprobar que Python está instalado
python --version >nul 2>nul
if errorlevel 1 (
    echo Python no esta instalado o no esta en el PATH.
    echo Descargalo desde https://www.python.org/downloads/
    echo e instala marcando la casilla "Add Python to PATH".
    pause
    exit /b 1
)

:: Comprobar la interfaz gráfica (customtkinter)
python -c "import customtkinter" >nul 2>nul
if errorlevel 1 (
    echo Instalando customtkinter...
    python -m pip install customtkinter
    if errorlevel 1 (
        echo Error al instalar customtkinter. Revisa tu conexion.
        pause
        exit /b 1
    )
)

:: Ejecutar la aplicacion
echo Iniciando la aplicacion...
python main.py
if errorlevel 1 (
    echo.
    echo La aplicacion termino con un error.
    pause
)