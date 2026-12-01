@echo off
REM ---------------------------------------------------------------
REM  RiskPilot - lancement de l'application Streamlit
REM ---------------------------------------------------------------
setlocal EnableExtensions
title RiskPilot
cd /d "%~dp0"

set "PORT=8501"
set "URL=http://127.0.0.1:8501"

REM ---- 1. Localiser Python -------------------------------------
set "PYTHON_EXE="
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    set "PYTHON_EXE=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
)
if not defined PYTHON_EXE (
    where python >nul 2>&1
    if not errorlevel 1 set "PYTHON_EXE=python"
)
if not defined PYTHON_EXE (
    where py >nul 2>&1
    if not errorlevel 1 set "PYTHON_EXE=py"
)
if not defined PYTHON_EXE (
    echo.
    echo Python n'a pas ete trouve sur cet ordinateur.
    echo Installez-le depuis https://www.python.org/downloads/ en cochant
    echo "Add python.exe to PATH", puis relancez ce fichier.
    echo.
    pause
    exit /b 1
)

REM ---- 2. L'application tourne-t-elle deja ? -------------------
powershell -NoProfile -Command "try { $r = Invoke-WebRequest -UseBasicParsing -TimeoutSec 3 'http://127.0.0.1:8501/_stcore/health'; if ($r.StatusCode -eq 200) { exit 0 } } catch { }; exit 1"
if not errorlevel 1 (
    echo RiskPilot est deja demarre : ouverture du navigateur.
    start "" "%URL%"
    timeout /t 3 >nul
    exit /b 0
)

REM ---- 3. Dependances ------------------------------------------
echo Verification des dependances (patientez)...
"%PYTHON_EXE%" -m pip install --quiet --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
    echo.
    echo ATTENTION : l'installation des dependances a echoue.
    echo Verifiez votre connexion Internet, puis relancez ce fichier.
    echo.
)

REM ---- 4. Demarrage + ouverture du navigateur une fois pret ---
echo.
echo Demarrage de RiskPilot sur %URL%
echo (fermez cette fenetre pour arreter l'application)
echo.
echo Si le navigateur affiche "Ce site est inaccessible", verifiez que
echo l'adresse commence bien par http:// et non par https://.
echo.

start "" /b powershell -NoProfile -Command "for ($i = 0; $i -lt 120; $i++) { try { $r = Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 'http://127.0.0.1:8501/_stcore/health'; if ($r.StatusCode -eq 200) { Start-Process '%URL%'; break } } catch { }; Start-Sleep -Seconds 1 }"

"%PYTHON_EXE%" -m streamlit run app.py --server.port=%PORT%

echo.
echo L'application s'est arretee.
echo Si un message d'erreur figure ci-dessus, copiez-le pour diagnostic.
pause
