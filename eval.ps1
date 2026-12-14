# PowerShell 5.1 equivalent of the Makefile. See docs/reproduce.md.
param(
    # Only eval-fresh and eval-fresh-l6 request inference.
    [ValidateSet('setup', 'data', 'index', 'eval', 'layer5', 'layer6', 'eval-fresh', 'eval-fresh-l6', 'verify', 'live', 'ui', 'parity', 'parity-check', 'test')]
    [string]$Target = 'eval',
    [ValidateSet('sqlite', 'hydradb')]
    [string]$Store = 'sqlite',
    [ValidateRange(1, 114)]
    [int]$Shards = 2,
    [string]$Python = 'python'
)
$ErrorActionPreference = 'Stop'

function Invoke-HeadsUpPython([string]$Interpreter) {
    & $Interpreter @args
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

$previousUtf8 = $env:PYTHONUTF8
Push-Location -LiteralPath $PSScriptRoot
try {
    $env:PYTHONUTF8 = '1'
    $venv = '.\.venv\Scripts\python.exe'
    if ($Target -eq 'setup') {
        Invoke-HeadsUpPython $Python -B scripts/fetch_data.py data
        Invoke-HeadsUpPython $Python -m venv .venv
        Invoke-HeadsUpPython $venv -m pip install -e 'vendor/selfgraph[code,mcp]' rank_bm25 fastembed numpy tiktoken pyarrow asgiref sqlparse rapidfuzz
    } elseif ($Target -eq 'parity') {
        Invoke-HeadsUpPython $venv -B scripts/parity.py
    } elseif ($Target -eq 'parity-check') {
        Invoke-HeadsUpPython $venv -B scripts/parity.py --check
    } elseif ($Target -eq 'test') {
        Invoke-HeadsUpPython $venv -B -m pytest -q -p no:cacheprovider tests
    } else {
        $exe = if ($Target -in 'data', 'verify') { $Python } else { $venv }
        Invoke-HeadsUpPython $exe -B scripts/fetch_data.py $Target.ToLowerInvariant() --store $Store.ToLowerInvariant() --shards $Shards
        if ($Target -eq 'eval') { Invoke-HeadsUpPython $venv -B scripts/verify_results.py }
    }
} finally {
    Pop-Location
    $env:PYTHONUTF8 = $previousUtf8
}
