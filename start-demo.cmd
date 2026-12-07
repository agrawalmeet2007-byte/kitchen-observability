@echo off
cd /d "%~dp0"
py run_demo.py
if errorlevel 1 pause
