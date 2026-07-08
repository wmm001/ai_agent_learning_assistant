$ErrorActionPreference = "Stop"

$python = "python"
if (Test-Path "C:\Users\wmm\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe") {
  $python = "C:\Users\wmm\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
}

& $python "$PSScriptRoot\app.py"
