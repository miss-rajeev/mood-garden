@echo off
REM Double-click this to launch the Mood Garden web dashboard.
REM It starts the local server and opens the garden in your browser.
REM Close this window (or press Ctrl+C) to stop the server.
cd /d "%~dp0"
".venv\Scripts\python.exe" webapp.py
pause
