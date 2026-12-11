@echo off
chcp 65001 >nul
title Renk Takip - LED Kontrol
cd /d "%~dp0"
echo ============================================================
echo   Renk Takip - LED Kontrol
echo ============================================================
echo.

rem ================================================================
rem  ADIM 1: Python var mi? Yoksa otomatik kur (yonetici izni gerekmez)
rem ================================================================
if exist "venv\Scripts\python.exe" goto kart
call :python_bul
if defined PYEXE goto venv_kur

echo [1/4] Python bulunamadi, otomatik kuruluyor (internet gerekli, 2-5 dk)...
where winget >nul 2>nul
if not errorlevel 1 (
  winget install -e --id Python.Python.3.14 --scope user --silent --accept-package-agreements --accept-source-agreements
  call :python_bul
)
if not defined PYEXE (
  echo       winget ile olmadi, python.org'dan indiriliyor...
  powershell -NoProfile -Command "Invoke-WebRequest -UseBasicParsing 'https://www.python.org/ftp/python/3.14.6/python-3.14.6-amd64.exe' -OutFile '%TEMP%\python-kurulum.exe'"
  if exist "%TEMP%\python-kurulum.exe" (
    "%TEMP%\python-kurulum.exe" /quiet InstallAllUsers=0 PrependPath=1 Include_test=0
    del "%TEMP%\python-kurulum.exe" >nul 2>nul
  )
  call :python_bul
)
if not defined PYEXE goto hata_python

:venv_kur
rem ================================================================
rem  ADIM 2: Sanal ortam (venv) + kutuphaneler (requirements.txt)
rem ================================================================
echo [2/4] Python bulundu: %PYEXE%
echo       Sanal ortam (venv) olusturuluyor ve kutuphaneler kuruluyor...
"%PYEXE%" -m venv venv || goto hata_python
"venv\Scripts\python.exe" -m pip install --upgrade pip >nul 2>nul
"venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  echo       Sabit surumler bu Python'a uymadi, uyumlu surumler kuruluyor...
  "venv\Scripts\python.exe" -m pip install opencv-python pyserial tinydb matplotlib || goto hata_pip
)
echo       Kurulum tamam. Bir dahaki acilista bu adim atlanir.

:kart
rem ================================================================
rem  ADIM 3: STM32 kartini programla
rem    a) STM32CubeIDE / STM32CubeProgrammer kuruluysa ST-LINK ile
rem    b) Yoksa: kart "NOD_G491RE" diski olarak gorunur, .bin oraya kopyalanir
rem ================================================================
set "CLI="
for /d %%D in ("C:\ST\STM32CubeIDE_*") do (
  for /f "delims=" %%F in ('dir /b /s "%%D\STM32_Programmer_CLI.exe" 2^>nul') do set "CLI=%%F"
)
if not defined CLI if exist "C:\Program Files\STMicroelectronics\STM32Cube\STM32CubeProgrammer\bin\STM32_Programmer_CLI.exe" set "CLI=C:\Program Files\STMicroelectronics\STM32Cube\STM32CubeProgrammer\bin\STM32_Programmer_CLI.exe"

if defined CLI (
  echo [3/4] Kart ST-LINK ile programlaniyor: firmware\RenkLed.bin
  "%CLI%" -c port=SWD -w "firmware\RenkLed.bin" 0x08000000 -v -rst -q
  if errorlevel 1 goto hata_kart
  goto uygulama
)
set "NOD="
for /f "usebackq delims=" %%L in (`powershell -NoProfile -Command "(Get-CimInstance Win32_LogicalDisk | Where-Object VolumeName -like 'NOD_*' | Select-Object -First 1).DeviceID"`) do set "NOD=%%L"
if defined NOD (
  echo [3/4] Kart surukle-birak ile programlaniyor: %NOD%
  copy /y "firmware\RenkLed.bin" "%NOD%\" >nul
  if errorlevel 1 goto hata_kart
  echo       Kart kendini programliyor, 8 sn bekleniyor...
  ping -n 9 127.0.0.1 >nul
  if exist "%NOD%\FAIL.TXT" (
    echo [HATA] Kart yuklemeyi reddetti:
    type "%NOD%\FAIL.TXT"
    goto hata_kart
  )
  goto uygulama
)
echo [UYARI] Kart bulunamadi (USB takili mi?). Kart programlanmadan devam ediliyor.

:uygulama
rem ================================================================
rem  ADIM 4: Uygulamayi baslat
rem ================================================================
echo [4/4] Uygulama baslatiliyor...
"venv\Scripts\python.exe" src\uygulama.py %*
echo.
echo Deney raporu tarayicida acildi (data\rapor.html).
echo.
echo Bitti. Pencereyi kapatabilirsiniz.
pause
exit /b 0

rem ---------------- yardimci: gercek Python 3.10+ bul ----------------
:python_bul
set "PYEXE="
for /f "delims=" %%I in ('python -c "import sys; print(sys.executable) if sys.version_info >= (3,10) else None" 2^>nul') do set "PYEXE=%%I"
if defined PYEXE exit /b 0
for /f "delims=" %%I in ('py -3 -c "import sys; print(sys.executable) if sys.version_info >= (3,10) else None" 2^>nul') do set "PYEXE=%%I"
if defined PYEXE exit /b 0
for /d %%P in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%P\python.exe" set "PYEXE=%%P\python.exe"
exit /b 0

:hata_kart
echo [HATA] Kart programlanamadi. USB kablosunu cikarip takin, tekrar deneyin.
echo        (Programlama sirasinda kabloyu cikarmayin.)
pause
exit /b 1

:hata_python
echo [HATA] Python kurulamadi. https://www.python.org/downloads/ adresinden elle kurun
echo        (kurarken "Add python.exe to PATH" kutusunu isaretleyin), sonra tekrar calistirin.
pause
exit /b 1

:hata_pip
echo [HATA] Kutuphaneler kurulamadi. Internet baglantisini kontrol edip tekrar deneyin.
echo        (Yarim kalan venv klasorunu silip tekrar calistirin.)
pause
exit /b 1