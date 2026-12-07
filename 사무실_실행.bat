@echo off
rem Education AI office (double-click to run)
cd /d "%~dp0"
python -m office.server
if errorlevel 1 pause
