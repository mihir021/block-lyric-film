@echo off
rem Windows without WSL: .\bl setup   .\bl film.py render --draft   (see tools\blocklyric\win.py)
setlocal
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=%~dp0..\venv-win\Scripts\python.exe"
if not exist "%PY%" (
  echo No Python here yet: py -3.11 -m venv .venv ^&^& .venv\Scripts\python -m pip install -r requirements.txt
  exit /b 1
)
"%PY%" -X utf8 -I "%~dp0tools\blocklyric\win.py" %*
exit /b %ERRORLEVEL%
