@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel%==0 (
    set "PYTHON=py -3"
) else (
    set "PYTHON=python"
)

if not exist .venv\Scripts\python.exe (
    %PYTHON% -m venv .venv
    if errorlevel 1 goto error
    .venv\Scripts\python.exe -m pip install --upgrade pip
    if errorlevel 1 goto error
    .venv\Scripts\python.exe -m pip install -r requirements.txt
    if errorlevel 1 goto error
)

.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto error
.venv\Scripts\python.exe app_web.py
if errorlevel 1 pause
exit /b

:error
echo No se pudo preparar el entorno. Comprueba que Python 3 esta instalado y agregado al PATH.
pause
exit /b 1
