@echo off
setlocal
title Civ4-GPT - Beyond the Sword
set "APP=%LOCALAPPDATA%\Civ4-GPT\app"
if not exist "%APP%\scripts\play.mjs" (
  echo Run Install.cmd first.
  pause
  exit /b 1
)
echo 1. New GPT game
echo 2. Resume latest GPT game
echo Q. Quit
choice /C 12Q /N /M "Choose 1, 2 or Q: "
if errorlevel 3 exit /b 0
if errorlevel 2 (set "mode=resume") else (set "mode=new")
node "%APP%\scripts\play.mjs" %mode%
set "result=%errorlevel%"
if not "%result%"=="0" pause
exit /b %result%
