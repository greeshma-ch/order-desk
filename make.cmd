@echo off
setlocal

set TARGET=%1
if "%TARGET%"=="" set TARGET=check

if "%TARGET%"=="check" goto check
if "%TARGET%"=="lint" goto lint
if "%TARGET%"=="test" goto test
if "%TARGET%"=="test-live" goto test_live
if "%TARGET%"=="e2e" goto e2e

echo Unknown target: %TARGET%
exit /b 1

:check
call :lint
if errorlevel 1 exit /b %errorlevel%
call :test
if errorlevel 1 exit /b %errorlevel%
exit /b 0

:lint
echo Running backend lint...
call "%~dp0backend\.venv\Scripts\ruff.exe" check "%~dp0backend"
if errorlevel 1 exit /b %errorlevel%
call "%~dp0backend\.venv\Scripts\ruff.exe" format --check "%~dp0backend"
if errorlevel 1 exit /b %errorlevel%
echo Running frontend lint and typecheck...
cd /d "%~dp0frontend"
call npm run lint
if errorlevel 1 exit /b %errorlevel%
call npm run typecheck
if errorlevel 1 exit /b %errorlevel%
cd /d "%~dp0"
exit /b 0

:test
echo Running backend tests...
call "%~dp0backend\.venv\Scripts\pytest.exe" -m "not live" -q
if errorlevel 1 exit /b %errorlevel%
echo Running frontend tests...
cd /d "%~dp0frontend"
call npm run test -- --run
if errorlevel 1 exit /b %errorlevel%
cd /d "%~dp0"
exit /b 0

:test_live
echo Running backend live tests...
call "%~dp0backend\.venv\Scripts\pytest.exe" -m live -q
if errorlevel 1 exit /b %errorlevel%
exit /b 0

:e2e
echo Running frontend e2e tests...
cd /d "%~dp0frontend" && npm run e2e
if errorlevel 1 exit /b %errorlevel%
cd /d "%~dp0"
exit /b 0
