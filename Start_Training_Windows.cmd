@rem SPDX-License-Identifier: MIT
@echo off
setlocal
cd /d "%~dp0"
set "CREDREVIEW_WHEEL=dist\credreview_workbench-0.6.2-py3-none-any.whl"
set "CREDREVIEW_TRAINING_DB=training.sqlite3"
if not exist ".venv\Scripts\python.exe" (
  where py >nul 2>nul
  if errorlevel 1 (
    python -m venv .venv
  ) else (
    py -3 -m venv .venv
  )
  if errorlevel 1 goto problem
)
".venv\Scripts\python.exe" -c "import sys; assert sys.version_info >= (3,11)" >nul 2>nul
if errorlevel 1 goto problem
".venv\Scripts\python.exe" -c "from importlib.metadata import version; assert version('credreview-workbench') == '0.6.2'; import credreview.experiment_3to1, credreview.web, uvicorn, cryptography; from credreview.core import WEIGHT_FORMULA, TALLY_RULE; assert WEIGHT_FORMULA == 'merit-v3'" >nul 2>nul
if errorlevel 1 (
  if not exist "%CREDREVIEW_WHEEL%" goto problem
  ".venv\Scripts\python.exe" -m pip install --no-input --force-reinstall "%CREDREVIEW_WHEEL%"
  if errorlevel 1 goto problem
)
if not exist "%CREDREVIEW_TRAINING_DB%" (
  ".venv\Scripts\python.exe" -m credreview --db "%CREDREVIEW_TRAINING_DB%" demo --seed
  if errorlevel 1 goto problem
)
echo Open http://127.0.0.1:8765 when startup is complete.
".venv\Scripts\python.exe" -m credreview --db "%CREDREVIEW_TRAINING_DB%" serve
if errorlevel 1 goto problem
exit /b 0
:problem
echo Startup failed. Install Python 3.11 or newer and see README.md.
pause
exit /b 1
