@echo off
rem Install RF-FLEX CPS for this user: Python (when it is missing), the program and shortcuts.
rem Remove: install-windows.cmd /remove
setlocal
set "DEST=%LOCALAPPDATA%\Programs\RF-FLEX-CPS"
set "MENU=%APPDATA%\Microsoft\Windows\Start Menu\Programs\RF-FLEX CPS.lnk"
for /f "usebackq delims=" %%d in (`powershell -NoProfile -Command "[Environment]::GetFolderPath('Desktop')"`) do set "DESKTOP=%%d"
set "LINK=%DESKTOP%\RF-FLEX CPS.lnk"

if /i "%~1"=="/remove" (
	rmdir /s /q "%DEST%" 2>nul
	del "%MENU%" "%LINK%" 2>nul
	echo RF-FLEX CPS is removed. Your firmware and settings are still in %LOCALAPPDATA%\RF-FLEX-CPS.
	pause
	exit /b 0
)

echo 1/3 Checking Python
call :findpython
if defined PYW goto havepython
echo Python 3 was not found. It is installed now with winget, for this user only.
winget install -e --id Python.Python.3.13 --scope user --accept-package-agreements --accept-source-agreements
set "PYW=%LOCALAPPDATA%\Programs\Python\Python313\pythonw.exe"
if exist "%PYW%" goto havepython
echo Python could not be installed. Install Python 3 from https://www.python.org and run this script again.
pause
exit /b 1
:havepython
echo Python: %PYW%

echo 2/3 Copying the program to %DEST%
if not exist "%DEST%" mkdir "%DEST%"
del /q "%DEST%\rf-flex-cps-site-*.zip" 2>nul
copy /y "%~dp0rfflex_cps.py" "%DEST%\" >nul
copy /y "%~dp0rf-flex.ico" "%DEST%\" >nul
copy /y "%~dp0rf-flex-cps-site-*.zip" "%DEST%\" >nul 2>nul

echo 3/3 Making the shortcuts (Start menu and desktop)
powershell -NoProfile -Command "$s=New-Object -ComObject WScript.Shell; foreach($p in @($env:MENU,$env:LINK)){ $l=$s.CreateShortcut($p); $l.TargetPath=$env:PYW; $l.Arguments='\"'+$env:DEST+'\rfflex_cps.py\"'; $l.WorkingDirectory=$env:DEST; $l.IconLocation=$env:DEST+'\rf-flex.ico'; $l.Description='RF-FLEX CPS'; $l.Save() }"

echo.
echo Done. Start RF-FLEX CPS with the shortcut on the desktop or in the Start menu.
echo Use Google Chrome or Microsoft Edge. The radio's update mode needs the WinUSB driver once (see README).
pause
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
