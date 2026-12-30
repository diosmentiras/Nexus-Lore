@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
if not exist "frontend\.output\server\index.mjs" goto setup
if exist "backend\.venv-win\Scripts\python.exe" goto launch
if exist "backend\.venv\Scripts\python.exe" goto launch
:setup
python run.py --setup
goto finished
:launch
python run.py
:finished
if errorlevel 1 pause
endlocal
