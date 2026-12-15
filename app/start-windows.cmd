@echo off
rem Start RF-FLEX CPS from this folder, without installing it
setlocal
cd /d "%~dp0"
call :findpython
if not defined PYW (
	echo Python 3 was not found. Use install-windows.cmd: it installs Python too.
	pause
	exit /b 1
)
start "" "%PYW%" "%~dp0rfflex_cps.py"
exit /b 0

:findpython
set "PYW="
for /f "delims=" %%i in ('py -3 -c "import sys;print(sys.exec_prefix)" 2^>nul') do set "PYW=%%i\pythonw.exe"
if defined PYW if exist "%PYW%" exit /b 0
set "PYW="
for /f "delims=" %%i in ('python -c "import sys;print(sys.exec_prefix)" 2^>nul') do set "PYW=%%i\pythonw.exe"
if defined PYW if exist "%PYW%" exit /b 0
set "PYW="
exit /b 1
