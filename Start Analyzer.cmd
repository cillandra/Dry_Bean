@echo off
setlocal
cd /d "%~dp0"
python start_analyzer.py %*
set "status=%ERRORLEVEL%"
if not "%status%"=="0" if not "%status%"=="130" pause
exit /b %status%
