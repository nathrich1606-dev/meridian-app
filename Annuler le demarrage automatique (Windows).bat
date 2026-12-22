@echo off
set "CIBLE=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Meridian.bat"
if exist "%CIBLE%" del "%CIBLE%"
if exist "%CIBLE%" (echo   Windows a refuse.) else (echo   C'est fait. Meridian ne se lancera plus tout seul.)
echo   S'il tourne encore, ferme sa fenetre.
pause
