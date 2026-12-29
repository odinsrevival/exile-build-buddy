@echo off
setlocal
title Build Exile Build Buddy.exe
cd /d "%~dp0"
echo.
echo  Building "Exile Build Buddy.exe". This takes a minute or two.
echo.
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
  where python >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo  Python isn't installed. Get Python 3 from https://www.python.org/downloads/
  echo  and tick "Add python.exe to PATH" in the installer, then run this again.
  echo.
  pause
  exit /b 1
)
echo  Installing PyInstaller, the free tool that makes the .exe ...
%PY% -m pip install --upgrade --quiet pyinstaller
if errorlevel 1 (
  echo  Couldn't install PyInstaller. Check your internet connection and try again.
  echo.
  pause
  exit /b 1
)
echo  Building ...
%PY% -m PyInstaller --noconfirm --clean --onefile --windowed --name "Exile Build Buddy" --icon buddy.ico --add-data "buddy.ico;." --add-data "game_names.txt;." --add-data "..\exile_buddy_data.txt;." --add-data "..\poe2filter rules;poe2filter rules" exile_buddy.pyw
if not exist "dist\Exile Build Buddy.exe" (
  echo.
  echo  The build failed. Scroll up to see why.
  echo.
  pause
  exit /b 1
)
move /y "dist\Exile Build Buddy.exe" "..\Exile Build Buddy.exe" >nul
rmdir /s /q build >nul 2>nul
rmdir /s /q dist >nul 2>nul
del /q "Exile Build Buddy.spec" >nul 2>nul
echo.
echo  Done. "Exile Build Buddy.exe" is now in the main folder. Everything it needs
echo  is inside it, so you can move it anywhere. Double-click it to start.
echo  (The usual way to get it is the GitHub Releases page; this is for
echo  building your own from these files.)
echo.
echo  Windows may warn the first time because the file isn't signed:
echo  click "More info", then "Run anyway".
echo.
pause
