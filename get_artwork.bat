@echo off
cd /d "%~dp0"
if exist .venv\Scripts\python.exe (.venv\Scripts\python.exe -m scripts.fetch_artwork) else (py -m scripts.fetch_artwork)
pause
