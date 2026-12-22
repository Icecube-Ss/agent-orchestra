@echo off
setlocal
cd /d "%~dp0"
python -X utf8 install.py --interactive
pause
