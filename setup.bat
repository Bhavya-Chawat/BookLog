@echo off
REM The one setup for BookLog. It asks: 1 = normal setup, 2 = Docker setup,
REM then explains and asks for everything step by step. Safe to run again.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup\setup.ps1" %*
pause
