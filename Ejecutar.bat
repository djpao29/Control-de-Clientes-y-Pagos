@echo off
chcp 65001 >nul
title Control de Clientes y Pagos

set "LOG=%~dp0ejecutar_log.txt"
echo === Ejecutar.bat iniciado el %DATE% %TIME% === > "%LOG%"

:: Ir a la carpeta del proyecto
cd /d "%~dp0"
echo Carpeta del proyecto: %CD% >> "%LOG%"

:: Comprobar que existe main.py
if not exist "main.py" (
    echo ERROR: main.py no existe en esta carpeta. >> "%LOG%"
    echo ERROR: main.py no existe en esta carpeta.
    pause
    exit /b 1
)

:: Localizar Python: primero python, si no el lanzador py de Windows
set "PY="
where python >nul 2>nul
if errorlevel 1 (
    where py >nul 2>nul
    if errorlevel 1 (
        echo ERROR: Python no esta instalado o no esta en el PATH. >> "%LOG%"
        echo Python no esta instalado o no esta en el PATH.
        echo Descargalo desde https://www.python.org/downloads/
        echo e instala marcando la casilla Add Python to PATH.
        pause
        exit /b 1
    )
    set "PY=py"
) else (
    set "PY=python"
)
echo Python seleccionado: %PY% >> "%LOG%"
%PY% --version >> "%LOG%" 2>&1

:: Comprobar la interfaz grafica (customtkinter)
%PY% -c "import customtkinter" >> "%LOG%" 2>&1
if errorlevel 1 (
    echo customtkinter no disponible, instalando... >> "%LOG%"
    %PY% -m pip install customtkinter >> "%LOG%" 2>&1
    if errorlevel 1 (
        echo Error al instalar customtkinter. Revisa tu conexion y el archivo ejecutar_log.txt
        pause
        exit /b 1
    )
)

:: Comprobar la biblioteca usada para generar comprobantes PDF
%PY% -c "import fpdf; assert int(fpdf.__version__.split('.')[0]) >= 2" >> "%LOG%" 2>&1
if errorlevel 1 (
    echo fpdf2 no disponible, instalando... >> "%LOG%"
    %PY% -m pip install "fpdf2>=2.8,<3" >> "%LOG%" 2>&1
    if errorlevel 1 (
        echo Error al instalar fpdf2. Revisa tu conexion y el archivo ejecutar_log.txt
        pause
        exit /b 1
    )
)

:: Comprobar la biblioteca usada para formatos regionales
%PY% -c "import babel" >> "%LOG%" 2>&1
if errorlevel 1 (
    echo Babel no disponible, instalando... >> "%LOG%"
    %PY% -m pip install "Babel>=2.15,<3" >> "%LOG%" 2>&1
    if errorlevel 1 (
        echo Error al instalar Babel. Revisa tu conexion y el archivo ejecutar_log.txt
        pause
        exit /b 1
    )
)

:: Ejecutar la aplicacion
echo Iniciando la aplicacion...
%PY% main.py
if errorlevel 1 (
    echo La aplicacion termino con un codigo de error >> "%LOG%"
    echo.
    echo La aplicacion termino con un error.
    echo Revisa el archivo ejecutar_log.txt de esta carpeta.
    pause
    exit /b 1
)
echo La aplicacion termino correctamente >> "%LOG%"

:: Nunca cerrar la ventana de golpe: pausar al final
pause
exit /b 0
