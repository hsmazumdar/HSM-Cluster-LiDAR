@echo off
rem 04_Download_USGS_3DEP_Data.bat - Downloads public USGS 3DEP data. Optional argument: pilots (default) | ia | sf | 50m | all.
rem Works when double-clicked from Explorer (window stays open) and from a command line.
rem Add --no-pause, or set NO_PAUSE=1, to skip the final "Press any key" prompt.
setlocal EnableExtensions
set "ROOT=%~dp0"
set "PAUSE_AT_END=1"
if "%NO_PAUSE%"=="1" set "PAUSE_AT_END=0"
set "FORWARD="
:parse
if "%~1"=="" goto run
if /I "%~1"=="--no-pause" (set "PAUSE_AT_END=0") else (set "FORWARD=%FORWARD% "%~1"")
shift
goto parse
:run
powershell -NoProfile -ExecutionPolicy Bypass -File "%ROOT%launchers\download_data.ps1" %FORWARD%
set "RC=%ERRORLEVEL%"
echo.
if "%RC%"=="0" (echo [04_Download_USGS_3DEP_Data.bat] finished successfully.) else (echo [04_Download_USGS_3DEP_Data.bat] FAILED with exit code %RC%.)
if "%PAUSE_AT_END%"=="1" pause
endlocal & exit /b %RC%
