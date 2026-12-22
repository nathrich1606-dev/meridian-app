@echo off
cd /d "%~dp0"
call trouver-python.bat
if not defined PY exit /b 1
set "CIBLE=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Meridian.bat"
>"%CIBLE%" echo @echo off
>>"%CIBLE%" echo cd /d "%~dp0"
>>"%CIBLE%" echo start "Meridian" /min cmd /c permanent.bat
if not exist "%CIBLE%" goto rate
start "Meridian" /min cmd /c permanent.bat
echo.
echo   C'est fait. Meridian tourne deja, dans une fenetre reduite en bas de l'ecran.
echo   Il se lancera tout seul quand tu ouvres ta session Windows.
echo   Ne deplace pas ce dossier. Si tu le deplaces, relance ce fichier.
echo.
timeout /t 8 >nul
start "" http://127.0.0.1:8420
pause
exit /b
:rate
echo   Windows a refuse. Envoie une capture de cette fenetre a Claude.
pause
