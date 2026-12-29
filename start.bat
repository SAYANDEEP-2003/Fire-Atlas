@echo off
rem Starts Fire Atlas on this computer. Double-click it, or run it from a terminal.
setlocal
cd /d "%~dp0"
title Fire Atlas

set "PY="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul && set "PY=python"
if not defined PY goto no_python

if not exist ".venv\Scripts\python.exe" (
  echo Preparing Fire Atlas. This happens only once.
  %PY% -m venv .venv
  if errorlevel 1 goto failed
)
fc /b "backend\requirements.txt" ".venv\installed.txt" >nul 2>nul
if errorlevel 1 (
  echo Installing the Python packages it needs.
  ".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -r "backend\requirements.txt"
  if errorlevel 1 goto failed
  copy /y "backend\requirements.txt" ".venv\installed.txt" >nul
)

cd backend
"..\.venv\Scripts\python.exe" -m fireatlas.cli serve --set-up %*
if errorlevel 1 goto failed
exit /b 0

:no_python
echo Fire Atlas needs Python 3.10 or newer. Get it from https://www.python.org/downloads/
echo and tick "Add python.exe to PATH" in its installer. Then start this file again.
pause
exit /b 1

:failed
echo.
echo Fire Atlas stopped. The lines above say why.
pause
exit /b 1
