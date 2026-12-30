@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -X utf8 -m idea_collector --open
) else (
    python -X utf8 -m idea_collector --open
)
if errorlevel 1 pause

