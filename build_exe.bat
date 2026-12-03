@echo off
rem Builds dist\NEXUS.exe - a single file that runs NEXUS on any Windows computer (no Python needed).
cd /d "%~dp0"
if exist .venv\Scripts\python.exe (set PY=.venv\Scripts\python.exe) else (set PY=python)
echo Installing the build tools...
%PY% -m pip install --quiet pyinstaller flask sqlalchemy
if errorlevel 1 goto fail
echo Building NEXUS.exe, this takes a minute...
%PY% -m PyInstaller --noconfirm --clean nexus.spec
if errorlevel 1 goto fail
echo.
echo Done: %~dp0dist\NEXUS.exe
echo Copy NEXUS.exe to any Windows computer and double-click it.
explorer dist
pause
exit /b 0
:fail
echo.
echo The build failed - see the messages above.
pause
exit /b 1
