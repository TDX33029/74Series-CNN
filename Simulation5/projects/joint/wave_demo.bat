@echo off
REM ===========================================================================
REM  wave_demo.bat  --  ModelSim GUI waveform demo of the 72-board netlist
REM
REM  Usage:
REM     wave_demo.bat                  reuse the image already staged
REM     wave_demo.bat mydigit.png 3    convert + stage this image, then open
REM
REM  What you get: the ModelSim window opens, compiles, runs ~30 s, and leaves
REM  a waveform showing RESULT3..0 (the B10 board's four output lines), the
REM  handshake, and all seven pipeline-stage pulses.
REM ===========================================================================
setlocal

set MS=C:\Program Files\Modelsim\win64
REM %~dp0 = <repo>\Simulation5\projects\joint\
REM   ..\..          -> <repo>\Simulation5
REM   %SIM5%\..      -> <repo>
set SIM5=%~dp0..\..
set ROOT=%SIM5%\..
set HOST=%SIM5%\host
set PROJ=%~dp0
set WORK=%ROOT%\.work_image

if not exist "%MS%\vsim.exe" (
  echo !! ModelSim not found at "%MS%"
  pause
  exit /b 1
)

REM --------------------------------------------------------------------------
REM  optional: convert an image
REM --------------------------------------------------------------------------
if not "%~1"=="" (
  echo [1/3] converting "%~1" ...
  python "%HOST%\make_input.py" "%~1" --out "%WORK%\vectors\img_0.hex" --label %2
  if errorlevel 1 ( pause & exit /b 1 )
)

if not exist "%WORK%\vectors\img_0.hex" (
  echo.
  echo !! no image staged in %WORK%\vectors\img_0.hex
  echo    stage one first:
  echo       python "%HOST%\run_image.py" --vector 3
  echo    or:
  echo       wave_demo.bat mydigit.png 3
  echo.
  pause
  exit /b 1
)

REM --------------------------------------------------------------------------
REM  stage weights (the testbench reads them from +wbase, i.e. %WORK%)
REM  IMPORTANT: never copy vectors\img_0.hex here -- that IS the image.
REM --------------------------------------------------------------------------
echo [2/3] staging weights ...
if not exist "%WORK%\vectors" mkdir "%WORK%\vectors"
xcopy /Y /Q "%ROOT%\weights\x28s\*.hex" "%WORK%\" >nul
for %%f in ("%ROOT%\weights\x28s\vectors\*.hex") do (
  if /i not "%%~nxf"=="img_0.hex" copy /Y "%%f" "%WORK%\vectors\" >nul
)
if not exist "%WORK%\conv1_weight.hex" (
  echo !! weight staging failed
  pause & exit /b 1
)

REM --------------------------------------------------------------------------
REM  drop the stock vector-0 golden references
REM
REM  The loop above copies every weights\x28s\vectors\*.hex except img_0.hex.
REM  That includes logit_0.hex / exp_*_0.hex, which are the golden answers for
REM  the STOCK MNIST vector 0 (the digit 0).  img_0.hex, however, is whatever
REM  image the user staged.  Comparing a digit-3 run against the digit-0
REM  reference makes the testbench report
REM        FAIL: vector 0 B10 hardware argmax 3 != expected 0
REM  even though the hardware is right.  run_image.py deletes these files for
REM  the same reason; this script has to do it too.
REM --------------------------------------------------------------------------
for %%f in (logit_0.hex exp_c1_0.hex exp_p1_0.hex exp_c2_0.hex exp_p2_0.hex exp_fc1_0.hex) do (
  if exist "%WORK%\vectors\%%f" del /Q "%WORK%\vectors\%%f" >nul
)

REM --------------------------------------------------------------------------
REM  launch
REM --------------------------------------------------------------------------
set MGLS_LICENSE_FILE=%MS%\LICENSE.TXT
set PATH=%MS%;%PATH%

REM the ROM images are read relative to the CWD, so start in run_v0
cd /d "%PROJ%run_v0"

echo [3/3] opening ModelSim GUI ...
echo.
echo   The run takes about 30 s.  When it finishes the waveform window shows
echo   RESULT3..0 -- their binary value is the recognised digit.
echo.
"%MS%\vsim.exe" -gui -do "do ../wave_demo.do"

endlocal
