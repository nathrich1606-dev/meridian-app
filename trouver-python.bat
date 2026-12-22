rem Cherche un vrai Python (le raccourci vide du Microsoft Store ne compte pas) et le met dans PY.
set "PY="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if defined PY exit /b 0
python -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>nul
if not errorlevel 1 set "PY=python"
if defined PY exit /b 0
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%D\python.exe" set PY="%%D\python.exe"
if defined PY exit /b 0
echo.
echo   Il manque Python sur cet ordinateur. C'est gratuit.
echo.
echo   1. Ouvre le Microsoft Store et cherche "Python 3.13" (Python Software Foundation).
echo   2. Clique sur Obtenir ou Installer, puis attends la fin.
echo   3. Relance ce fichier.
echo.
pause
exit /b 1
