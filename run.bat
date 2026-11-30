@echo off
REM Starts BookLog the way it was set up with setup.bat. If both ways are set up, it asks.
REM It can also be told: run.bat normal  /  run.bat docker  /  run.bat stop (stops Docker)
setlocal
cd /d "%~dp0"

set "NORMAL="
set "DOCKER="
if exist "backend\venv\Scripts\python.exe" set "NORMAL=1"
if exist "docker\settings.env" set "DOCKER=1"

if /i "%~1"=="normal" goto normal
if /i "%~1"=="docker" goto docker
if /i "%~1"=="stop" goto stop
if not defined NORMAL if not defined DOCKER (
    echo BookLog is not set up yet. Double-click setup.bat first.
    pause
    exit /b 1
)
if not defined DOCKER goto normal

echo.
echo   BookLog: what do you want to do?
echo.
if defined NORMAL echo     [1] Start the normal version     http://localhost:5173
echo     [2] Start the Docker version     http://localhost:5175
echo     [3] Stop the Docker version      your data is kept
echo.
set "CHOICE="
set /p "CHOICE=  Type a number and press Enter: "
if "%CHOICE%"=="1" if defined NORMAL goto normal
if "%CHOICE%"=="2" goto docker
if "%CHOICE%"=="3" goto stop
echo Nothing was started.
pause
exit /b 1

:docker
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup\docker.ps1" -Action Start
pause
exit /b

:stop
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup\docker.ps1" -Action Stop
pause
exit /b

:normal
if not defined NORMAL (
    echo The normal version is not set up. Run setup.bat and choose 1.
    pause
    exit /b 1
)
REM Start the PostgreSQL service if it is stopped (any version). Start Neo4j yourself in Neo4j Desktop.
for /f "tokens=2" %%s in ('sc query state^= all ^| findstr /r /c:"SERVICE_NAME: postgresql"') do (
    sc query %%s | find "RUNNING" >nul || net start %%s >nul 2>&1
)

start "BookLog API (port 8000)" cmd /k "cd /d %~dp0backend && venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000"
start "BookLog Web (port 5173)" cmd /k "cd /d %~dp0frontend && npm run dev"

timeout /t 6 /nobreak >nul
start "" http://localhost:5173
start "" http://localhost:8000/health
echo.
echo BookLog is starting in two new windows. Close them to stop.
