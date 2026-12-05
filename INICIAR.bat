@echo off
chcp 65001 >nul
title SpriteForge
cd /d "%~dp0"

where node >nul 2>nul
if errorlevel 1 (
  echo Node.js nao encontrado. Instale em https://nodejs.org e rode de novo.
  pause
  exit /b 1
)

set "PM=npm"
call pnpm --version >nul 2>nul
if not errorlevel 1 set "PM=pnpm"

if not exist node_modules (
  echo Instalando dependencias na primeira vez ^(%PM%^)...
  call %PM% install
  if errorlevel 1 (
    echo Falha ao instalar as dependencias.
    pause
    exit /b 1
  )
)

echo Abrindo o SpriteForge em http://localhost:3000 ...
start "" /min cmd /c "timeout /t 6 /nobreak >nul & start http://localhost:3000"
call %PM% run dev
pause
