@echo off
REM ===========================================================================
REM  Simulation5 - one-click runner for the per-group ModelSim simulations
REM
REM  Usage:
REM     run_group.bat b10            run group B10 head-less, print the verdict
REM     run_group.bat b10 gui        open the ModelSim GUI on project B10
REM     run_group.bat all            run all 12 groups in sequence
REM
REM  Each "group" is ONE flat DUT containing every board of that group
REM  (e.g. B09 = 12 FC2 boards).  The 72-board joint system lives in
REM  projects\joint -- see run_joint.bat.
REM ===========================================================================
setlocal
set MS=C:\intelFPGA\18.0\modelsim_ase\win32aloem
set HERE=%~dp0
set PROJ=%HERE%projects

if "%~1"=="" goto usage
if /i "%~1"=="all" goto all
if /i "%~1"=="joint" goto joint

set G=%~1
if not exist "%PROJ%\%G%\%G%.mpf" (
  echo !! no such group: %G%
  echo    available: b01 b02 b03 b04 b05 b06 b07 b08 b09 b10 b11 b12 joint
  exit /b 1
)

if /i "%~2"=="gui" goto gui

echo === running group %G% ===
cd /d "%PROJ%\%G%"
"%MS%\vsim.exe" -c -do "run -all; quit -f" tb_%G%_dut
exit /b %ERRORLEVEL%

:gui
echo === opening ModelSim GUI on %G% ===
cd /d "%PROJ%\%G%"
echo     (compiles, runs, then STAYS OPEN -- no -c, no quit)
"%MS%\vsim.exe" -gui -do "do gui.do"
exit /b 0

:all
echo === running all 12 groups ===
for %%g in (b01 b02 b03 b04 b05 b06 b07 b08 b09 b10 b11 b12) do (
  echo.
  echo --- %%g ---
  cd /d "%PROJ%\%%g"
  "%MS%\vsim.exe" -c -do "run -all; quit -f" tb_%%g_dut | findstr /C:"RESULT"
)
exit /b 0

:joint
echo === 72-board joint system, 16 vectors ===
echo     (takes ~85 min; runs one vector at a time to stay under the CPU cap)
bash "%HERE%work\run_joint_vectors.sh"
exit /b %ERRORLEVEL%

:usage
echo Usage:
echo   run_group.bat b10          run group B10 head-less
echo   run_group.bat b10 gui      open ModelSim GUI on B10
echo   run_group.bat all          run all 12 groups
echo   run_group.bat joint        run the 72-board 16-vector regression
echo.
echo Groups: b01 b02 b03 b04 b05 b06 b07 b08 b09 b10 b11 b12
exit /b 0
