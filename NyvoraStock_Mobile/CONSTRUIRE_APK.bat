@echo off
setlocal
title NyvoraStock - Construction de l'application Android
color 0B
cd /d "%~dp0"

echo ============================================================
echo   NyvoraStock -- Construction de l'application ANDROID (.apk)
echo ============================================================
echo.

where flutter >nul 2>nul
if errorlevel 1 (
    echo [ERREUR] Flutter n'est pas installe ou pas dans le PATH.
    pause
    exit /b 1
)

rem "NyvoraStock Files" est synchronise par Google Drive, qui passe les dossiers en
rem lecture seule et empeche Gradle de nettoyer build\ : on construit dans une copie locale.
set "COPIE=%LOCALAPPDATA%\NyvoraStock_Mobile_build"

echo [1/3] Copie du projet dans %COPIE% ...
robocopy "%~dp0." "%COPIE%" /MIR /DCOPY:T /A-:R /XD build .dart_tool .gradle .kotlin .cxx .idea APK /XF *.iml /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 (
    echo [ERREUR] Copie du projet echouee.
    pause
    exit /b 1
)
echo   OK.
echo.

echo [2/3] Construction des APK (plusieurs minutes)...
pushd "%COPIE%"
rem Paquets pris dans le cache local d'abord : la connexion Internet n'est pas toujours stable.
call flutter pub get --offline
if errorlevel 1 call flutter pub get
call flutter build apk --release --no-pub --split-per-abi --target-platform android-arm,android-arm64
set "RESULTAT=%errorlevel%"
popd
if not "%RESULTAT%"=="0" (
    echo [ERREUR] Construction echouee : voir les messages ci-dessus.
    pause
    exit /b 1
)
echo.

echo [3/3] Copie des APK dans le dossier APK...
if not exist "APK" mkdir "APK"
copy /y "%COPIE%\build\app\outputs\flutter-apk\app-arm64-v8a-release.apk" "APK\NyvoraStock-arm64-v8a.apk" >nul
copy /y "%COPIE%\build\app\outputs\flutter-apk\app-armeabi-v7a-release.apk" "APK\NyvoraStock-armeabi-v7a.apk" >nul
echo.
echo ============================================================
echo   Termine !
echo   APK\NyvoraStock-arm64-v8a.apk   : la plupart des telephones
echo   APK\NyvoraStock-armeabi-v7a.apk : anciens telephones 32 bits
echo ============================================================
pause
