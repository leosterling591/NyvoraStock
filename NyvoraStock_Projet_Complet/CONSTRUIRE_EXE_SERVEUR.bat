@echo off
setlocal
title NyvoraStock - Construction du Poste Serveur
color 0B
cd /d "%~dp0"

echo ============================================================
echo   NyvoraStock -- Construction du POSTE SERVEUR (.exe)
echo   (Ce poste hebergera les donnees partagees)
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
rem Seul l'ancien .exe est retire : dist_serveur\data et dist_serveur\backups peuvent contenir les vraies donnees.
if exist "dist_serveur\NyvoraStock-Serveur.exe" del /q "dist_serveur\NyvoraStock-Serveur.exe" 2>nul
if exist "dist_serveur\NyvoraStock-Serveur.exe" (
    echo [ERREUR] NyvoraStock-Serveur.exe est ouvert : fermez l'application puis relancez ce script.
    pause
    exit /b 1
)
if exist "NyvoraStock-Serveur.spec" del /q "NyvoraStock-Serveur.spec"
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

echo [4/4] Construction de NyvoraStock-Serveur.exe...
python -m PyInstaller --onefile --windowed ^
  --add-data "frontend.html;." ^
  --add-data "assets;assets" ^
  --add-data "data\secrets.env;." ^
  --hidden-import secret_store ^
  --icon assets\icons\nyvorastock.ico ^
  --name "NyvoraStock-Serveur" ^
  --distpath dist_serveur ^
  launcher_serveur.py

if not exist "dist_serveur\NyvoraStock-Serveur.exe" (
    echo [ERREUR] La construction a echoue.
    pause
    exit /b 1
)

rem Dossier data VIDE : data\ contient secrets.env (et parfois une base de test), rien de cela ne doit etre livre.
if not exist "dist_serveur\data" mkdir "dist_serveur\data"

echo.
echo ============================================================
echo   TERMINE !
echo   %cd%\dist_serveur\NyvoraStock-Serveur.exe
echo.
echo   Copie tout le dossier "dist_serveur" sur le PC qui jouera le
echo   role de serveur (celui qui reste allume). Double-clic dessus :
echo   une fenetre affichera l'adresse IP a donner aux Postes Client.
echo ============================================================
pause
