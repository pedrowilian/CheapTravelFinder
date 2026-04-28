@echo off
cd /d "%~dp0"

:: Create logs directory if it doesn't exist
if not exist "logs" mkdir logs

:: Activate virtual environment and run email report
call .venv\Scripts\activate.bat
python -m cheap_travel_finder email-report >> logs\daily_%date:~-4,4%%date:~-7,2%%date:~-10,2%.log 2>&1
