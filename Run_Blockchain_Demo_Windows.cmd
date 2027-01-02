@rem SPDX-License-Identifier: MIT
@echo off
setlocal
cd /d "%~dp0"
where node >nul 2>nul
if errorlevel 1 goto node_missing
where npm >nul 2>nul
if errorlevel 1 goto node_missing
if not exist ".venv\Scripts\python.exe" (
  where py >nul 2>nul
  if errorlevel 1 (
    python -m venv .venv
  ) else (
    py -3 -m venv .venv
  )
  if errorlevel 1 goto problem
)
set "PYTHON=%CD%\.venv\Scripts\python.exe"
"%PYTHON%" -m pip install --no-input --force-reinstall "dist\credreview_workbench-0.7.0-py3-none-any.whl"
if errorlevel 1 goto problem
if not exist "src\chain\node_modules\ethers\package.json" (
  call npm --prefix src/chain ci --omit=optional --ignore-scripts --no-fund --no-audit
  if errorlevel 1 goto problem
)
set "OUT=gate-output\run-%RANDOM%-%RANDOM%"
if exist "%OUT%" goto problem
node src\chain\controls.cjs --out "%OUT%"
if errorlevel 1 goto problem
"%PYTHON%" scripts\render_gate.py "%OUT%" "%OUT%\Replay.html"
if errorlevel 1 goto problem
echo Local contract checks passed. Results in %OUT%.
start "" "%OUT%\Replay.html"
exit /b 0
:node_missing
echo Install Node.js with npm to re-run the contract. For offline replay open CredReview_Reviewer_Demo.html.
pause
exit /b 1
:problem
echo Local chain exercise failed. Check Python 3.11+, Node.js, npm and dependency installation.
pause
exit /b 1
