@echo off
cd /d "%~dp0"
where node >nul 2>nul
if errorlevel 1 (
 echo Instala Node.js y abre esta ventana de nuevo.
 pause
 exit /b 1
)
node scripts/configure.mjs
if errorlevel 1 (
 pause
 exit /b 1
)
node scripts/serve.mjs
pause
