# Windows equivalent of `make eval`. Usage: .\eval.ps1 [-Store hydradb|sqlite] [-Agents]
param([string]$Store = "hydradb", [switch]$Agents)
$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"
$py = ".\.venv\Scripts\python.exe"
& $py eval\run_layer1.py --store $Store
if ($Agents) { & $py eval\run_layer2.py prepare --store $Store; & $py eval\run_layer2.py run }
else { & $py eval\run_layer2.py regrade }
& $py eval\run_layer2.py report
