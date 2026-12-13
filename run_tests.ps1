$root = $PSScriptRoot
$docs = Join-Path $root "docs"
New-Item -ItemType Directory -Force $docs | Out-Null
$log = Join-Path $docs "test_results.txt"
"Test run: $(Get-Date -Format s)" | Set-Content -Encoding utf8 $log

$failed = 0
foreach ($app in "api_app", "client_app") {
    Push-Location (Join-Path $root $app)
    $header = "===== $app ====="
    Write-Host $header -ForegroundColor Cyan
    $header | Add-Content -Encoding utf8 $log
    $out = & ".\venv\Scripts\python.exe" -m pytest -v 2>&1 | Out-String
    $code = $LASTEXITCODE
    Write-Host $out
    $out | Add-Content -Encoding utf8 $log
    if ($code -ne 0) { $failed = 1 }
    Pop-Location
}
if ($failed -eq 0) { Write-Host "ALL TESTS PASSED" -ForegroundColor Green } else { Write-Host "TEST FAILURES" -ForegroundColor Red }