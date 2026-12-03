@echo off
cd /d "%~dp0"
if not exist latest.json python pipeline.py orders.csv
start "" http://127.0.0.1:8080
python app.py
pause
