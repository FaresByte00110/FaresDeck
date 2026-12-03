@echo off
REM ======================================================================
REM  Fares Deck - build all three Windows executables on your own PC.
REM
REM  Run from the FaresDeck repository root:
REM      packaging\build-windows.bat
REM
REM  What it does:
REM    1. Makes sure the three needed Pythons exist (downloads the
REM       official installers from python.org on first run):
REM         Python 3.8.10 32-bit  -> Win7 32-bit build
REM         Python 3.8.10 64-bit  -> Win7 64-bit build
REM         Python 3.12.x 64-bit  -> Win11 64-bit build
REM    2. Installs pyserial + PyInstaller + pytest + Pillow into each.
REM    3. Runs the test suite, builds each .exe, smoke-tests it
REM       (FaresDeck.exe --self-test), and builds the Inno Setup
REM       installer when Inno Setup is installed.
REM
REM  Output: dist\FaresDeck-Win7-x86.exe (+ Setup), dist\FaresDeck-Win7-x64.exe
REM          (+ Setup), dist\FaresDeck-Win11-x64.exe (+ Setup)
REM  Needs: internet on first run. No admin rights needed except for the
REM  Inno Setup installers (optional step, skipped when iscc is missing).
REM ======================================================================
setlocal EnableDelayedExpansion

cd /d "%~dp0.."
set "ROOT=%CD%"
set "BUILD=C:\FaresDeckBuild"
if not exist "%BUILD%" mkdir "%BUILD%"

echo.
echo === Fares Deck local build ===
echo Repo: %ROOT%
echo.

REM ---- ensure the three Pythons exist -------------------------------
call :ensure_python "3.8.10" "32" "%BUILD%\py38-32" "https://www.python.org/ftp/python/3.8.10/python-3.8.10.exe"
if errorlevel 1 goto :fail
call :ensure_python "3.8.10" "64" "%BUILD%\py38-64" "https://www.python.org/ftp/python/3.8.10/python-3.8.10-amd64.exe"
if errorlevel 1 goto :fail
call :ensure_python "3.12.4" "64" "%BUILD%\py312-64" "https://www.python.org/ftp/python/3.12.4/python-3.12.4-amd64.exe"
if errorlevel 1 goto :fail

REM ---- build each target --------------------------------------------
call :build_one "%BUILD%\py38-32\python.exe" "requirements-win7.txt" "packaging\fares_deck_win7_32.spec" "FaresDeck-Win7-x86.exe" "FaresDeck-Win7-x86-Setup.exe" "x86"
if errorlevel 1 goto :fail
call :build_one "%BUILD%\py38-64\python.exe" "requirements-win7.txt" "packaging\fares_deck_win7_64.spec" "FaresDeck-Win7-x64.exe" "FaresDeck-Win7-x64-Setup.exe" "x64"
if errorlevel 1 goto :fail
call :build_one "%BUILD%\py312-64\python.exe" "requirements-win11.txt" "packaging\fares_deck_win11_64.spec" "FaresDeck-Win11-x64.exe" "FaresDeck-Win11-x64-Setup.exe" "x64"
if errorlevel 1 goto :fail

echo.
echo === ALL BUILDS OK ===
echo   dist\FaresDeck-Win7-x86.exe
echo   dist\FaresDeck-Win7-x64.exe
echo   dist\FaresDeck-Win11-x64.exe
echo   (+ the matching *-Setup.exe installers, when Inno Setup is present)
echo.
pause
exit /b 0

:fail
echo.
echo === BUILD FAILED - see the error above ===
echo.
pause
exit /b 1

REM ---- :ensure_python version arch targetdir url ---------------------
REM Installs the Python if targetdir\python.exe does not exist yet.
:ensure_python
set "PYVER=%~1"
set "PYARCH=%~2"
set "PYDIR=%~3"
set "PYURL=%~4"
if exist "%PYDIR%\python.exe" (
  echo [ok] Python %PYVER% %PYARCH%-bit already at %PYDIR%
  exit /b 0
)
echo [..] Downloading Python %PYVER% %PYARCH%-bit ...
set "INSTALLER=%BUILD%\python-%PYVER%-%PYARCH%.exe"
powershell -NoProfile -Command "Invoke-WebRequest -Uri '%PYURL%' -OutFile '%INSTALLER%'"
if errorlevel 1 (
  echo [!!] Download failed: %PYURL%
  exit /b 1
)
echo [..] Installing Python %PYVER% %PYARCH%-bit to %PYDIR% ...
"%INSTALLER%" /quiet InstallAllUsers=0 PrependPath=0 Include_test=0 TargetDir="%PYDIR%"
if errorlevel 1 (
  echo [!!] Python installer failed.
  exit /b 1
)
if not exist "%PYDIR%\python.exe" (
  echo [!!] Python did not appear at %PYDIR%
  exit /b 1
)
echo [ok] Python %PYVER% %PYARCH%-bit installed.
exit /b 0

REM ---- :build_one python.exe requirements spec exe setup arch --------
:build_one
set "PY=%~1"
set "REQ=%~2"
set "SPEC=%~3"
set "EXE=%~4"
set "SETUP=%~5"
set "ARCH=%~6"
echo.
echo ===== Building %EXE% =====
"%PY%" -m pip install --upgrade pip --quiet
if errorlevel 1 exit /b 1
"%PY%" -m pip install -r "%REQ%" --quiet
if errorlevel 1 exit /b 1
"%PY%" -m pip install pillow --quiet
if errorlevel 1 exit /b 1
"%PY%" -m pytest -q
if errorlevel 1 (
  echo [!!] Tests failed for %EXE%
  exit /b 1
)
"%PY%" packaging\generate_icon.py
if errorlevel 1 exit /b 1
"%PY%" -m PyInstaller "%SPEC%" --noconfirm
if errorlevel 1 (
  echo [!!] PyInstaller failed for %EXE%
  exit /b 1
)
if not exist "dist\%EXE%" (
  echo [!!] Expected output missing: dist\%EXE%
  exit /b 1
)
echo [..] Smoke-testing dist\%EXE% ...
"dist\%EXE%" --self-test
if errorlevel 1 (
  echo [!!] Self-test failed for %EXE%
  exit /b 1
)
where iscc >nul 2>nul
if errorlevel 1 (
  echo [--] Inno Setup not found - skipping installer for %EXE%
  echo      Install Inno Setup 6 from https://jrsoftware.org/isdl.php to build it.
) else (
  iscc /DAppExe=%EXE% /DAppArch=%ARCH% /DSetupName=%SETUP% packaging\fares_deck.iss
  if errorlevel 1 (
    echo [!!] Inno Setup failed for %EXE%
    exit /b 1
  )
)
echo [ok] %EXE% built and smoke-tested.
exit /b 0
