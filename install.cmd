@echo off
setlocal
cd /d "%~dp0"
python -X utf8 install.py --interactive
if errorlevel 1 pause
