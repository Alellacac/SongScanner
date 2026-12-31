@echo off
rem Instalador de SongScanner para Windows: doble clic. Lanza install.ps1 sin tocar la configuracion de PowerShell
rem (-ExecutionPolicy Bypass solo vale para esta ejecucion). El avance se muestra en esta misma ventana.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" %*
exit /b %ERRORLEVEL%
