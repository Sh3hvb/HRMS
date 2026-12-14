@echo off
cd /d "%~dp0"
if not exist .venv (
  python -m venv .venv || (echo Install Python 3.10 or newer from python.org and tick "Add to PATH" & pause & exit /b 1)
)
.venv\Scripts\python -c "import flask, openpyxl, zk, waitress" 2>nul || .venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python run.py
pause
