@echo off
setlocal
cd /d "%~dp0"
where.exe node.exe >nul 2>&1
if errorlevel 1 (
  echo Please install Node.js 24 LTS from https://nodejs.org/ and try again.
  pause
  exit /b 1
)
node ".\scripts\install.mjs" %*
set "result=%errorlevel%"
pause
exit /b %result%
