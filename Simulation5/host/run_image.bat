@echo off
REM ===========================================================================
REM  run_image.bat  --  thin wrapper around run_image.py
REM
REM  Usage (both spellings work):
REM     run_image.bat sim.png
REM     run_image.bat sim.png 2                  ^ old form, bare digit
REM     run_image.bat sim.png --label 2          ^ new form
REM     run_image.bat sim.png --no-invert        ^ dark background sample
REM     run_image.bat --vector 3                 ^ replay a stock MNIST vector
REM
REM  All the real work lives in run_image.py (polarity, staging, the golden
REM  reference cleanup, the 28x28 preview).  This file only exists so the
REM  command can be typed without the .py extension.  Do NOT put logic here --
REM  the previous version did, and it drifted out of sync with the Python
REM  script: it kept staging the stale logit_0.hex, so every custom image was
REM  compared against the wrong golden answer, and it had a leftover half
REM  "vsim" command whose line-continuation swallowed the next three lines.
REM ===========================================================================
setlocal

set HOST=%~dp0

where python >nul 2>&1
if errorlevel 1 (
  echo !! python not found on PATH
  pause
  exit /b 1
)

REM ---- backwards compatibility ------------------------------------------
REM The old .bat took the expected digit as a bare second argument:
REM     run_image.bat img.png 7
REM run_image.py wants --label 7.  Translate ONLY that exact shape -- if the
REM first argument starts with "-" or the second is not a single digit, pass
REM everything through untouched so the normal option syntax keeps working.
if "%~1"=="" goto plain
set A1=%~1
if "%A1:~0,1%"=="-" goto plain
if "%~2"=="" goto plain
echo %~2| findstr /R "^[0-9]$" >nul
if errorlevel 1 goto plain

python "%HOST%\run_image.py" "%~1" --label %~2 %3 %4 %5 %6 %7 %8 %9
goto done

:plain
python "%HOST%\run_image.py" %*

:done
set RC=%ERRORLEVEL%

if %RC%==0 exit /b 0
echo.
echo !! run_image.py exited with code %RC%
if %RC%==3 echo    (3 = the image had no ink; check the polarity)
pause
exit /b %RC%
