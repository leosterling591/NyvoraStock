@echo off
setlocal
title NyvoraStock - Test sur le telephone (USB)
color 0B
cd /d "%~dp0"

echo ============================================================
echo   NyvoraStock -- Lancement sur le telephone branche en USB
echo ============================================================
echo.
echo   Avant de continuer :
echo   - telephone branche avec un cable USB de donnees ;
echo   - "Debogage USB" active dans les Options pour les developpeurs ;
echo   - "Autoriser le debogage USB ?" accepte sur le telephone.
echo.
pause

rem Meme copie locale que CONSTRUIRE_APK.bat (Google Drive bloque Gradle dans "NyvoraStock Files").
set "COPIE=%LOCALAPPDATA%\NyvoraStock_Mobile_build"
robocopy "%~dp0." "%COPIE%" /MIR /DCOPY:T /A-:R /XD build .dart_tool .gradle .kotlin .cxx .idea APK /XF *.iml /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 (
    echo [ERREUR] Copie du projet echouee.
    pause
    exit /b 1
)

pushd "%COPIE%"
call flutter devices
echo.
echo Construction, installation et lancement (plusieurs minutes la premiere fois).
echo Les messages de l'application s'affichent ici. Touche q pour arreter.
echo.
call flutter pub get --offline
if errorlevel 1 call flutter pub get
call flutter run --release --no-pub
popd
pause
