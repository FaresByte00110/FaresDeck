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
REM       Windows 7 note: the machine's root certificates are too old
REM       to verify python.org, so the download skips TLS verification
REM       and instead checks the file against the MD5 checksum published
REM       on python.org before running it.
REM    2. Installs pyserial + PyInstaller 5.13.2 + pytest + Pillow.
REM    3. Runs the test suite, builds each .exe, smoke-tests it
REM       (FaresDeck.exe --self-test), and builds the Inno Setup
REM       installer when Inno Setup is installed.
REM
REM  Output: dist\FaresDeck-Win7-x86.exe (+ Setup), dist\FaresDeck-Win7-x64.exe
REM          (+ Setup), dist\FaresDeck-Win11-x64.exe (+ Setup)
REM          On 32-bit Windows only the 32-bit exe is built - it runs on
REM          64-bit Windows 7 and Windows 11 too.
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

REM ---- is this a 32-bit Windows? -------------------------------------
REM A 64-bit Python cannot install on 32-bit Windows, so on such a
REM machine only the 32-bit build is produced. That exe runs on 64-bit
REM Windows 7 and Windows 11 too, so nothing is lost functionally.
set "OS64=1"
if /i "%PROCESSOR_ARCHITECTURE%"=="x86" set "OS64=0"
if "%OS64%"=="0" (
  echo [--] 32-bit Windows detected: building the 32-bit exe only.
  echo      It runs on 64-bit Windows 7 and Windows 11 too.
)

REM ---- download whichever architecture is still missing --------------
REM MD5 checksums published on https://www.python.org/downloads/release/python-3810/
if not defined PY38_32 (
  call :ensure_python "3.8.10" "32" "%BUILD%\py38-32" "https://www.python.org/ftp/python/3.8.10/python-3.8.10.exe" "b355cfc84b681ace8908ae50908e8761" "27204536"
  if errorlevel 1 goto :fail
  set "PY38_32=%BUILD%\py38-32\python.exe"
)
if "%OS64%"=="1" if not defined PY38_64 (
  call :ensure_python "3.8.10" "64" "%BUILD%\py38-64" "https://www.python.org/ftp/python/3.8.10/python-3.8.10-amd64.exe" "62cf1a12a5276b0259e8761d4cf4fe42" "28296784"
  if errorlevel 1 goto :fail
  set "PY38_64=%BUILD%\py38-64\python.exe"
)

REM ---- build each target (all with the Win7-safe toolchain) ----------
call :build_one "%PY38_32%" "requirements-win7.txt" "packaging\fares_deck_win7_32.spec" "FaresDeck-Win7-x86.exe" "FaresDeck-Win7-x86-Setup.exe" "x86"
if errorlevel 1 goto :fail
if "%OS64%"=="1" (
  call :build_one "%PY38_64%" "requirements-win7.txt" "packaging\fares_deck_win7_64.spec" "FaresDeck-Win7-x64.exe" "FaresDeck-Win7-x64-Setup.exe" "x64"
  if errorlevel 1 goto :fail
  call :build_one "%PY38_64%" "requirements-win7.txt" "packaging\fares_deck_win11_64.spec" "FaresDeck-Win11-x64.exe" "FaresDeck-Win11-x64-Setup.exe" "x64"
  if errorlevel 1 goto :fail
) else (
  echo [--] Skipping the 64-bit builds - this Windows is 32-bit.
)

echo.
if "%OS64%"=="1" (
  echo === ALL BUILDS OK ===
  echo   dist\FaresDeck-Win7-x86.exe
  echo   dist\FaresDeck-Win7-x64.exe
  echo   dist\FaresDeck-Win11-x64.exe
  echo   (+ the matching *-Setup.exe installers, when Inno Setup is present)
) else (
  echo === BUILD OK - 32-bit exe only ===
  echo   dist\FaresDeck-Win7-x86.exe
  echo   This exe runs on 32-bit and 64-bit Windows 7 and Windows 11.
  echo   (+ FaresDeck-Win7-x86-Setup.exe, when Inno Setup is present)
)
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

REM ---- :ensure_python version arch targetdir url md5 size ------------
REM Installs the Python if targetdir\python.exe does not exist yet.
:ensure_python
set "PYVER=%~1"
set "PYARCH=%~2"
set "PYDIR=%~3"
set "PYURL=%~4"
set "PYMD5=%~5"
set "PYSIZE=%~6"
if exist "%PYDIR%\python.exe" (
  echo [ok] Python %PYVER% %PYARCH%-bit already at %PYDIR%
  exit /b 0
)
echo [..] Downloading Python %PYVER% %PYARCH%-bit ...
set "INSTALLER=%BUILD%\python-%PYVER%-%PYARCH%.exe"
call :download_file "%PYURL%" "%INSTALLER%" "%PYMD5%" "%PYSIZE%"
if errorlevel 1 (
  echo [ERROR] Could not download a good copy of the Python installer.
  echo         URL: %PYURL%
  echo         Check your internet connection, then run the script again.
  exit /b 1
)
echo [..] Installing Python %PYVER% %PYARCH%-bit to %PYDIR% ...
"%INSTALLER%" /quiet /norestart InstallAllUsers=0 PrependPath=0 Include_test=0 TargetDir="%PYDIR%"
if errorlevel 1 (
  echo [ERROR] Python installer failed.
  for %%F in ("%INSTALLER%") do echo         Installer: %%F (%%~zF bytes - expected %PYSIZE% bytes)
  echo         If the size looks wrong, delete the file and run again.
  exit /b 1
)
if not exist "%PYDIR%\python.exe" (
  echo [ERROR] Python did not appear at %PYDIR%
  exit /b 1
)
echo [ok] Python %PYVER% %PYARCH%-bit installed.
exit /b 0

REM ---- :download_file url dest expected-md5 expected-size ----------
REM Downloads a file and verifies it against the published MD5.
REM Tries: Python urllib (unverified TLS - Win7's root certs are too old
REM for python.org), then certutil, then bitsadmin. Returns 0 on success.
:download_file
set "DL_URL=%~1"
set "DL_DEST=%~2"
set "DL_MD5=%~3"
set "DL_SIZE=%~4"
if exist "%DL_DEST%" del "%DL_DEST%"
if defined PY38_32 (
  "%PY38_32%" -c "import urllib.request,ssl,sys; ctx=ssl._create_unverified_context(); data=urllib.request.urlopen(sys.argv[1],context=ctx).read(); open(sys.argv[2],'wb').write(data)" "%DL_URL%" "%DL_DEST%" >nul 2>nul
) else if defined PY38_64 (
  "%PY38_64%" -c "import urllib.request,ssl,sys; ctx=ssl._create_unverified_context(); data=urllib.request.urlopen(sys.argv[1],context=ctx).read(); open(sys.argv[2],'wb').write(data)" "%DL_URL%" "%DL_DEST%" >nul 2>nul
)
call :check_file "%DL_DEST%" "%DL_MD5%" "%DL_SIZE%"
if not errorlevel 1 exit /b 0
if exist "%DL_DEST%" del "%DL_DEST%"
echo [..] Python download failed or checksum mismatch, trying certutil ...
certutil -urlcache -f "%DL_URL%" "%DL_DEST%" >nul 2>nul
call :check_file "%DL_DEST%" "%DL_MD5%" "%DL_SIZE%"
if not errorlevel 1 exit /b 0
if exist "%DL_DEST%" del "%DL_DEST%"
echo [..] certutil failed, trying bitsadmin ...
bitsadmin /transfer FaresDeckDownload /download /priority normal "%DL_URL%" "%DL_DEST%" >nul 2>nul
call :check_file "%DL_DEST%" "%DL_MD5%" "%DL_SIZE%"
if not errorlevel 1 exit /b 0
if exist "%DL_DEST%" del "%DL_DEST%"
exit /b 1

REM ---- :check_file file expected-md5 expected-size --------------------
REM Returns 0 when the file looks right: MD5 match when a Python is
REM available to compute it, otherwise an exact size match.
:check_file
if not exist "%~1" exit /b 1
set "MD5PY="
if defined PY38_32 set "MD5PY=%PY38_32%"
if not defined MD5PY if defined PY38_64 set "MD5PY=%PY38_64%"
if not defined MD5PY (
  for %%F in ("%~1") do if "%%~zF"=="%~3" exit /b 0
  exit /b 1
)
set "GOTMD5="
set "MD5TMP=%TEMP%\faresdeck-md5.txt"
if exist "%MD5TMP%" del "%MD5TMP%"
REM NOTE: do not capture the hash with FOR /F - a quoted exe path at the
REM start of a FOR /F command breaks on cmd (quote stripping). Writing
REM the hash to a temp file and reading it with SET /P works instead.
"%MD5PY%" -c "import hashlib,sys; open(sys.argv[2],'w').write(hashlib.md5(open(sys.argv[1],'rb').read()).hexdigest())" "%~1" "%MD5TMP%" >nul 2>nul
if exist "%MD5TMP%" set /p GOTMD5=<"%MD5TMP%"
if exist "%MD5TMP%" del "%MD5TMP%"
if /i "%GOTMD5%"=="%~2" exit /b 0
exit /b 1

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
  echo [ERROR] Tests failed for %EXE%
  exit /b 1
)
"%PY%" packaging\generate_icon.py
if errorlevel 1 exit /b 1
"%PY%" -m PyInstaller "%SPEC%" --noconfirm
if errorlevel 1 (
  echo [ERROR] PyInstaller failed for %EXE%
  exit /b 1
)
if not exist "dist\%EXE%" (
  echo [ERROR] Expected output missing: dist\%EXE%
  exit /b 1
)
echo [..] Smoke-testing dist\%EXE% ...
"dist\%EXE%" --self-test
if errorlevel 1 (
  echo [ERROR] Self-test failed for %EXE%
  exit /b 1
)
where iscc >nul 2>nul
if errorlevel 1 (
  echo [--] Inno Setup not found - skipping installer for %EXE%
  echo      Install Inno Setup 6 from https://jrsoftware.org/isdl.php to build it.
) else (
  iscc /DAppExe=%EXE% /DAppArch=%ARCH% /DSetupName=%SETUP% packaging\fares_deck.iss
  if errorlevel 1 (
    echo [ERROR] Inno Setup failed for %EXE%
    exit /b 1
  )
)
echo [ok] %EXE% built and smoke-tested.
exit /b 0
