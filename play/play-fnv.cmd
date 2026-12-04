@echo off
rem Fallout: New Vegas through nv-rs, local build from ~/src/nv-rs (RDP mouse + resizable window patches).
rem   play-fnv          normal
rem   play-fnv stepped  game threads one at a time (slower; test for the Continue/Zion Canyon loader crash)
rem Game folder: set FNV_DIR to override the default Steam path (e.g. a different Steam library).
rem Every run keeps its own log: %USERPROFILE%\dl\fnv-logs\game-<date>-<time>.log (its last lines name the
rem place of a crash). game-latest.log is a copy of the newest one. Logs older than 14 days are deleted.
set NV_D3D9=real
set NV_SOUND=out
set NV_LOCAL_MODEL_LOG=1
if /i "%1"=="stepped" set NV_THREADS=stepped
if not defined FNV_DIR set "FNV_DIR=C:\Program Files (x86)\Steam\steamapps\common\Fallout New Vegas"
if not exist "%FNV_DIR%\FalloutNV.exe" (
  echo FalloutNV.exe not found in "%FNV_DIR%". Install FNV or set FNV_DIR.
  exit /b 1
)
set "LOGDIR=%USERPROFILE%\dl\fnv-logs"
if not exist "%LOGDIR%" mkdir "%LOGDIR%"
for /f %%t in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd-HHmmss"') do set "STAMP=%%t"
set "LOG=%LOGDIR%\game-%STAMP%.log"
forfiles /p "%LOGDIR%" /m game-*.log /d -14 /c "cmd /c del @path" >nul 2>&1
echo nv-rs %STAMP%: logging to %LOG%
"%USERPROFILE%\src\nv-rs\target\play-opt\nv-viewer.exe" "%FNV_DIR%" > "%LOG%" 2>&1
set "CODE=%ERRORLEVEL%"
copy /y "%LOG%" "%USERPROFILE%\dl\game-latest.log" >nul
echo nv-rs exited with %CODE%. Log: %LOG%
