@echo off
cd /d "%~dp0"
call trouver-python.bat
if not defined PY exit /b 1
%PY% meridian.py
pause
