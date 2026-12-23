@echo off
setlocal
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "import PySide6, pyqtgraph, serial, numpy" >nul 2>nul
    if %ERRORLEVEL%==0 goto launch_venv
)

set "PY_CMD="
where py >nul 2>nul
if %ERRORLEVEL%==0 (
    py -3 --version >nul 2>nul && set "PY_CMD=py -3"
)
if not defined PY_CMD (
    where python >nul 2>nul && set "PY_CMD=python"
)
if not defined PY_CMD (
    echo Python 3 bulunamadi. Lutfen python.org uzerinden Python 3.10+ kurun.
    pause
    exit /b 1
)

%PY_CMD% -c "import PySide6, pyqtgraph, serial, numpy" >nul 2>nul
if %ERRORLEVEL%==0 (
    where pythonw >nul 2>nul
    if %ERRORLEVEL%==0 if "%PY_CMD%"=="python" (
        start "" pythonw main.py %*
        exit /b 0
    )
    %PY_CMD% main.py %*
    exit /b 0
)

if not exist ".venv\Scripts\python.exe" (
    echo Sanal ortam olusturuluyor...
    %PY_CMD% -m venv .venv
    if errorlevel 1 (
        echo Sanal ortam olusturulamadi.
        pause
        exit /b 1
    )
)

echo Gerekli Python paketleri kuruluyor (ilk kurulumda internet gerekir)...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
    echo Paket kurulumu basarisiz oldu. Internet baglantinizi kontrol edin.
    pause
    exit /b 1
)

:launch_venv
if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" main.py %*
) else (
    ".venv\Scripts\python.exe" main.py %*
)
