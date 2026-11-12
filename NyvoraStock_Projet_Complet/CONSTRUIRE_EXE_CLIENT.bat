@echo off
setlocal
title NyvoraStock - Construction du Poste Client
color 0B
cd /d "%~dp0"

echo ============================================================
echo   NyvoraStock -- Construction du POSTE CLIENT (.exe)
echo   (Ce poste garde une copie locale des donnees et se
echo    synchronise avec le Poste Serveur -- voir
echo    SYNCHRONISATION_HORS_LIGNE.md)
echo ============================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [ERREUR] Python n'est pas installe ou pas dans le PATH.
    echo Installe-le depuis https://python.org/downloads
    echo ^(coche "Add python.exe to PATH" pendant l'installation^)
    pause
    exit /b 1
)

echo [1/4] Python detecte :
python --version
echo.

echo [2/4] Installation des dependances...
python -m pip install --upgrade pip >nul
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo [ERREUR] Installation des dependances echouee.
    pause
    exit /b 1
)
echo   OK.
echo.

echo [3/4] Nettoyage d'une construction precedente...
if exist "build" rmdir /s /q "build"
rem Seul l'ancien .exe est retire : dist_client peut contenir la copie locale des donnees de ce poste.
if exist "dist_client\NyvoraStock-Client.exe" del /q "dist_client\NyvoraStock-Client.exe" 2>nul
if exist "dist_client\NyvoraStock-Client.exe" (
    echo [ERREUR] NyvoraStock-Client.exe est ouvert : fermez l'application puis relancez ce script.
    pause
    exit /b 1
)
if exist "NyvoraStock-Client.spec" del /q "NyvoraStock-Client.spec"
echo   OK.
echo.

rem --- Verification du secret de licence -------------------------------
rem Le .exe livre doit embarquer le MEME secret que celui qui fabrique les
rem cles (generer_licence.py), sinon aucune licence ne sera acceptee.
python -c "import sys, licence; sys.exit(1 if licence.secret_non_configure() else 0)"
if errorlevel 1 (
    echo [ERREUR] Aucun secret de licence configure sur ce poste.
    echo          Les .exe construits refuseraient toutes les licences.
    echo.
    echo          Corrige avec :  python outils_secrets.py init
    echo          puis relance ce script.
    pause
    exit /b 1
)
echo   Secret de licence detecte.
echo.

if not exist "data\secrets.env" (
    echo [ERREUR] data\secrets.env introuvable.
    echo          Lance :  python outils_secrets.py init
    pause
    exit /b 1
)

echo [4/4] Construction de NyvoraStock-Client.exe...
python -m PyInstaller --onefile --windowed ^
  --add-data "frontend.html;." ^
  --add-data "assets;assets" ^
  --add-data "data\secrets.env;." ^
  --hidden-import server ^
  --hidden-import db ^
  --hidden-import licence ^
  --hidden-import secret_store ^
  --icon assets\icons\nyvorastock.ico ^
  --name "NyvoraStock-Client" ^
  --distpath dist_client ^
  launcher_client.py

if not exist "dist_client\NyvoraStock-Client.exe" (
    echo [ERREUR] La construction a echoue.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo   TERMINE !
echo   %cd%\dist_client\NyvoraStock-Client.exe
echo.
echo   Copie NyvoraStock-Client.exe sur chaque autre poste de
echo   l'entreprise. Ce poste garde desormais SA PROPRE copie locale
echo   des donnees (dossier "data" cree a cote de l'exe au premier
echo   lancement) : cela lui permet de continuer a fonctionner
echo   (produits, stock, clients, fournisseurs, documents) meme si la
echo   connexion au Poste Serveur venait a manquer, puis de renvoyer
echo   automatiquement au Serveur tout ce qui a ete fait des que la
echo   connexion revient. Voir SYNCHRONISATION_HORS_LIGNE.md.
echo   Au premier double-clic, il demandera l'adresse IP affichee sur
echo   le Poste Serveur.
echo ============================================================
pause
