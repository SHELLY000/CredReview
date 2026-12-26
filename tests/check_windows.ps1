# SPDX-License-Identifier: MIT
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
$base = Join-Path ([System.IO.Path]::GetTempPath()) ("credreview-" + [guid]::NewGuid())
$server = $null
Push-Location $repo
try {
  New-Item -ItemType Directory -Path $base, (Join-Path $base "dist") | Out-Null
  Copy-Item Start_Training_Windows.cmd $base
  $version = python -c "from credreview import __version__; print(__version__)"
  if ($LASTEXITCODE -ne 0) { throw "Could not read the expected software version." }
  Copy-Item "dist/credreview_workbench-${version}-py3-none-any.whl" (Join-Path $base "dist")
  $db = Join-Path $base "training.sqlite3"
  python -m credreview --db $db demo --seed
  if ($LASTEXITCODE -ne 0) { throw "Could not initialise the Windows smoke workspace." }
  $server = Start-Process cmd.exe -ArgumentList '/d','/c','Start_Training_Windows.cmd' -WorkingDirectory $base -PassThru
  $healthy = $false
  for ($attempt = 0; $attempt -lt 60; $attempt++) {
    if ($server.HasExited) { break }
    try {
      $health = Invoke-RestMethod -Uri 'http://127.0.0.1:8765/api/health' -TimeoutSec 2
      $healthy = $health.version -eq $version
      if ($healthy) { break }
    } catch {
      Start-Sleep -Seconds 2
    }
  }
  if (!$healthy) { throw "The packaged Windows launcher did not start the expected release." }
  $run = Join-Path $base "browser"
  python tests/check_browser.py --out $run
  if ($LASTEXITCODE -ne 0) { throw "The browser acceptance did not pass." }
  $bundle = Join-Path $run "browser-evidence.json"
  # SEC2-001: this smoke run has no external witness checkpoint, so accept the
  # internally consistent prefix explicitly instead of failing the guard that
  # rejects unchecked heads (mirrors `verify --allow-prefix` in the docs).
  python -m credreview verify $bundle --allow-prefix
  if ($LASTEXITCODE -ne 0) { throw "The exported ledger did not verify." }
  $backup = Join-Path $base "restored.sqlite3"
  python -c "import sqlite3,sys; a=sqlite3.connect(sys.argv[1]); b=sqlite3.connect(sys.argv[2]); a.backup(b); b.close(); a.close()" $db $backup
  if ($LASTEXITCODE -ne 0) { throw "SQLite backup failed." }
  python -c "import sys; from credreview.core import Store; s=Store(sys.argv[1]); assert s.batch('audit1','LIVE-TEST-2')['release']['candidate']=='LC-018'" $backup
  if ($LASTEXITCODE -ne 0) { throw "The restored database did not contain the expected approval." }
} finally {
  if ($server -and !$server.HasExited) {
    taskkill /PID $server.Id /T /F | Out-Null
    $server.WaitForExit()
  }
  if (Test-Path -LiteralPath $base) { Remove-Item -LiteralPath $base -Recurse -Force }
  Pop-Location
}
