@echo off
cd /d "%~dp0"
set "PY=py -3"
where py >nul 2>nul || set "PY=python"
%PY% -c "import PySide6, numpy" >nul 2>nul && goto start
echo First start: installing PySide6 and numpy ...
echo Erster Start: PySide6 und numpy werden installiert ...
%PY% -m pip install PySide6 numpy
if errorlevel 1 (
  echo.
  echo The installation failed. Is Python installed?  https://www.python.org
  echo Die Installation hat nicht geklappt. Ist Python installiert?
  pause
  exit /b 1
)
:start
set "PW=pyw -3"
where pyw >nul 2>nul || set "PW=pythonw"
start "" %PW% wededitor.py "%~1"
