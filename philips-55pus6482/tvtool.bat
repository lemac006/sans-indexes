@echo off
rem tvtool pentru Windows. Exemple:  tvtool conectare 192.168.1.50   /   tvtool diagnostic
setlocal
set "SCRIPT=%~dp0tvtool.py"
where py >nul 2>nul
if %errorlevel%==0 (set "PY=py -3") else (set "PY=python")
if "%~1"=="" (
  %PY% "%SCRIPT%" --help
  echo.
  echo Deschide un terminal in acest folder si scrie, de exemplu:  tvtool conectare 192.168.1.50
  pause
  exit /b 0
)
%PY% "%SCRIPT%" %*
exit /b %errorlevel%
