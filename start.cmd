@echo off
set "PYTHONUTF8=1"
cd /d "%~dp0"
where ffmpeg >nul || (echo Install FFmpeg and reopen terminal & pause & exit /b 1)
if not exist .web\Scripts\python.exe (
  if defined BASSLAB_CI (
    python -m venv .web || exit /b 1
  ) else (
    py -3.12 -m venv .web || (pause & exit /b 1)
  )
)
set "PY=.web\Scripts\python.exe"
fc /b web.txt .web\web.txt >nul 2>&1 || goto install
fc /b requirements.txt .web\requirements.txt >nul 2>&1 && goto run
:install
"%PY%" -m pip install torch==2.6.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cpu || (pause & exit /b 1)
"%PY%" -m pip install -r web.txt || (pause & exit /b 1)
copy /y web.txt .web\
copy /y requirements.txt .web\
:run
if defined BASSLAB_CI goto test
"%PY%" server.py
pause
exit /b 0
:test
"%PY%" -m unittest -v
