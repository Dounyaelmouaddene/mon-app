@echo off
REM ---------------------------------------------------------------
REM  RiskPilot - premier envoi du projet sur GitHub
REM  Une fenetre de connexion GitHub s'ouvre au premier push.
REM ---------------------------------------------------------------
setlocal EnableExtensions
title RiskPilot - envoi vers GitHub
cd /d "%~dp0"

set "GIT=%LOCALAPPDATA%\Programs\PortableGit\cmd\git.exe"
if not exist "%GIT%" (
    echo Git portable est introuvable dans :
    echo   %LOCALAPPDATA%\Programs\PortableGit
    echo.
    echo Reinstallez Git puis relancez ce fichier.
    echo.
    pause
    exit /b 1
)
set "PATH=%LOCALAPPDATA%\Programs\PortableGit\cmd;%LOCALAPPDATA%\Programs\PortableGit\ucrt64\bin;%PATH%"

echo.
echo ============================================================
echo   Envoi du projet vers :
echo   https://github.com/Dounyaelmouaddene/mon-app
echo ============================================================
echo.
echo Une fenetre "Git Credential Manager" ou une page du navigateur
echo va s'ouvrir. Connectez-vous avec le compte GitHub
echo Dounyaelmouaddene, puis autorisez l'acces.
echo.
echo Laissez cette fenetre ouverte jusqu'au message final.
echo.

"%GIT%" push -u origin main
if errorlevel 1 (
    echo.
    echo ------------------------------------------------------------
    echo ECHEC du push.
    echo Verifiez que :
    echo   - le depot https://github.com/Dounyaelmouaddene/mon-app existe ;
    echo   - vous vous etes bien connecte avec le bon compte GitHub ;
    echo   - la connexion Internet fonctionne.
    echo ------------------------------------------------------------
    echo.
    pause
    exit /b 1
)

echo.
echo ------------------------------------------------------------
echo Push termine : le code est sur GitHub, branche main.
echo ------------------------------------------------------------
echo.
echo Etape suivante : https://share.streamlit.io
echo   New app -^> depot Dounyaelmouaddene/mon-app -^> branche main
echo   Main file path : app.py
echo.
pause
