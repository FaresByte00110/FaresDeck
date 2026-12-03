@echo off
REM ======================================================================
REM  Fares Deck - build all three Windows executables on your own PC.
REM
REM  Run from the FaresDeck repository root:
REM      packaging\build-windows.bat
REM
REM  What it does:
REM    1. Finds your existing Python 3.8 (the last Python that runs on
REM       Windows 7) and uses it. If a needed architecture is missing
REM       (32-bit for the Win7 32-bit build, 64-bit for the others), it
REM       downloads the official Python 3.8.10 installer from python.org
REM       and installs it to C:\FaresDeckBuild\ on first run.
REM    2. Installs pyserial + PyInstaller 5.13.2 + pytest + Pillow.
REM    3. Runs the test suite, builds each .exe, smoke-tests it
REM       (FaresDeck.exe --self-test), and builds the Inno Setup
REM       installer when Inno Setup is installed.
REM
REM  Output: dist\FaresDeck-Win7-x86.exe (+ Setup), dist\FaresDeck-Win7-x64.exe
REM          (+ Setup), dist\FaresDeck-Win11-x64.exe (+ Setup)
REM  Needs: internet only if a Python architecture is missing.
REM  No admin rights needed except for the Inno Setup installers
REM  (optional step, skipped when iscc is missing).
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

REM ---- find your existing Python 3.8 (32-bit and/or 64-bit) ----------
set "PY38_32="
set "PY38_64="
call :detect_python38
if defined PY38_32 echo [ok] Found Python 3.8 32-bit: %PY38_32%
if defined PY38_64 echo [ok] Found Python 3.8 64-bit: %PY38_64%
if not defined PY38_32 if not defined PY38_64 (
  echo [--] No Python 3.8 found - it will be downloaded below.
)

REM ---- download whichever architecture is still missing --------------
if not defined PY38_32 (
  call :ensure_python "3.8.10" "32" "%BUILD%\py38-32" "https://www.python.org/ftp/python/3.8.10/python-3.8.10.exe"
  if errorlevel 1 goto :fail
  set "PY38_32=%BUILD%\py38-32\python.exe"
)
if not defined PY38_64 (
  call :ensure_python "3.8.10" "64" "%BUILD%\py38-64" "https://www.python.org/ftp/python/3.8.10/python-3.8.10-amd64.exe"
  if errorlevel 1 goto :fail
  set "PY38_64=%BUILD%\py38-64\python.exe"
)

REM ---- build each target (all with the Win7-safe toolchain) ----------
call :build_one "%PY38_32%" "requirements-win7.txt" "packaging\fares_deck_win7_32.spec" "FaresDeck-Win7-x86.exe" "FaresDeck-Win7-x86-Setup.exe" "x86"
if errorlevel 1 goto :fail
call :build_one "%PY38_64%" "requirements-win7.txt" "packaging\fares_deck_win7_64.spec" "FaresDeck-Win7-x64.exe" "FaresDeck-Win7-x64-Setup.exe" "x64"
if errorlevel 1 goto :fail
call :build_one "%PY38_64%" "requirements-win7.txt" "packaging\fares_deck_win11_64.spec" "FaresDeck-Win11-x64.exe" "FaresDeck-Win11-x64-Setup.exe" "x64"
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

REM ---- :detect_python38 ----------------------------------------------
REM Probes the py launcher and plain python for a Python 3.8 and records
REM its real python.exe path per architecture in PY38_32 / PY38_64.
:detect_python38
for %%L in ("py -3.8-32" "py -3.8-64" "py -3.8" "python") do (
  for /f "tokens=*" %%V in ('%%~L -c "import sys; print(sys.version_info[0]*10+sys.version_info[1])" 2^>nul') do (
    if "%%V"=="38" (
      for /f "tokens=*" %%B in ('%%~L -c "import struct; print(struct.calcsize(\"P\")*8)" 2^>nul') do (
        for /f "tokens=*" %%E in ('%%~L -c "import sys; print(sys.executable)" 2^>nul') do (
          if "%%B"=="32" if not defined PY38_32 set "PY38_32=%%E"
          if "%%B"=="64" if not defined PY38_64 set "PY38_64=%%E"
        )
      )
    )
  )
)
exit /b 0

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
REM Download with Python itself (urllib) - works even on Windows 7 where
REM PowerShell 2.0 has no Invoke-WebRequest. Fall back to certutil,
REM then bitsadmin, when no Python is available yet.
if defined PY38_32 (
  "%PY38_32%" -c "import urllib.request,sys; urllib.request.urlretrieve(sys.argv[1], sys.argv[2])" "%PYURL%" "%INSTALLER%"
) else if defined PY38_64 (
  "%PY38_64%" -c "import urllib.request,sys; urllib.request.urlretrieve(sys.argv[1], sys.argv[2])" "%PYURL%" "%INSTALLER%"
) else (
  certutil -urlcache -f "%PYURL%" "%INSTALLER%" >nul 2>nul
)
if not exist "%INSTALLER%" (
  echo [..] First download method failed, trying bitsadmin ...
  bitsadmin /transfer FaresDeckDownload /download /priority normal "%PYURL%" "%INSTALLER%" >nul 2>nul
)
if not exist "%INSTALLER%" (
  echo [!!] Download failed: %PYURL%
  echo      Check your internet connection, then run the script again.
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
