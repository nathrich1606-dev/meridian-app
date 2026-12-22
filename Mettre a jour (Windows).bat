@echo off
cd /d "%~dp0"
call trouver-python.bat
if not defined PY exit /b 1
%PY% meridian.py --maj
if errorlevel 1 goto rate
echo   Ferme maintenant la fenetre noire de Meridian, puis lance
echo   "Demarrage automatique (Windows).bat".
echo.
pause
exit /b
:rate
echo.
echo   La mise a jour a echoue. Envoie une capture de cette fenetre a Claude.
pause
