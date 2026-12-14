[CmdletBinding()]
param(
    [string]$PythonPath,
    [string]$EvidenceDirectory
)

$ErrorActionPreference = "Stop"

if ($env:OS -ne "Windows_NT") {
    throw "This acceptance runner must execute on Windows."
}

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..\..\..")).Path
if ([string]::IsNullOrWhiteSpace($PythonPath)) {
    $pythonCommand = Get-Command python.exe -ErrorAction Stop
    $PythonPath = $pythonCommand.Source
}
if (-not (Test-Path -LiteralPath $PythonPath -PathType Leaf)) {
    throw "The selected Python executable does not exist: $PythonPath"
}

if ([string]::IsNullOrWhiteSpace($EvidenceDirectory)) {
    $evidenceId = [guid]::NewGuid().ToString("N")
    $EvidenceDirectory = Join-Path ([IO.Path]::GetTempPath()) ("AutonomousEngineeringCrashRecovery-" + $evidenceId)
}
$EvidenceDirectory = [IO.Path]::GetFullPath($EvidenceDirectory)
New-Item -ItemType Directory -Path $EvidenceDirectory -Force | Out-Null

$gitCommand = Get-Command git.exe -ErrorAction Stop
$headSha = & $gitCommand.Source -C $repoRoot rev-parse HEAD
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($headSha)) {
    throw "Could not identify the checked-out Git commit."
}
$branch = & $gitCommand.Source -C $repoRoot branch --show-current
if ($LASTEXITCODE -ne 0) {
    throw "Could not identify the checked-out Git branch."
}
$pythonVersion = & $PythonPath --version 2>&1
if ($LASTEXITCODE -ne 0) {
    throw "The selected Python interpreter could not report its version."
}

$startedAt = [DateTimeOffset]::UtcNow
$logPath = Join-Path $EvidenceDirectory "pytest-crash-recovery.log"
$junitPath = Join-Path $EvidenceDirectory "pytest-crash-recovery.junit.xml"
$manifestPath = Join-Path $EvidenceDirectory "environment.json"

$testSelectors = @(
    "tests/test_autonomous_engineering_pending_task_state.py::test_task_owner_epoch_recovers_after_abrupt_worker_process_exit",
    "tests/test_autonomous_engineering_pending_task_state.py::test_crash_before_owner_atomic_replace_keeps_last_committed_epoch",
    "tests/test_autonomous_engineering_checkpoint_recovery.py::test_checkpoint_watcher_real_process_stops_before_restore",
    "tests/test_autonomous_engineering_checkpoint_recovery.py::test_checkpoint_watcher_recovers_after_abrupt_process_kill_and_restores_same_patch",
    "tests/test_autonomous_engineering_checkpoint_recovery.py::test_checkpoint_store_lock_is_released_after_abrupt_owner_exit",
    "tests/test_autonomous_engineering_checkpoint_recovery.py::test_checkpoint_store_lock_is_exclusive_across_processes_and_recovers_after_crash"
)

$manifest = [ordered]@{
    started_at_utc = $startedAt.ToString("o")
    completed_at_utc = $null
    os_version = [Environment]::OSVersion.Version.ToString()
    powershell_version = $PSVersionTable.PSVersion.ToString()
    python_executable = $PythonPath
    python_version = ($pythonVersion -join " ").Trim()
    repository = $repoRoot
    branch = $branch.Trim()
    commit_sha = $headSha.Trim()
    test_selectors = $testSelectors
    result = "not_started"
    exit_code = $null
}

Push-Location $repoRoot
try {
    $pytestArguments = @("-m", "pytest", "-q") + $testSelectors + @("--junitxml", $junitPath)
    & $PythonPath @pytestArguments *> $logPath
    $pytestExitCode = $LASTEXITCODE
    $manifest.result = if ($pytestExitCode -eq 0) { "passed" } else { "failed" }
    $manifest.exit_code = $pytestExitCode
    $manifest.completed_at_utc = [DateTimeOffset]::UtcNow.ToString("o")
    $manifest | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $manifestPath -Encoding UTF8

    Get-Content -LiteralPath $logPath
    if ($pytestExitCode -ne 0) {
        throw "Windows crash/recovery acceptance failed with exit code $pytestExitCode. Evidence: $EvidenceDirectory"
    }
} finally {
    Pop-Location
}

Write-Host "PASS: Windows process-crash, task-owner fencing, checkpoint watcher restart, lock release, and patch restore tests passed."
Write-Host "Evidence directory: $EvidenceDirectory"
Write-Host "This test runner uses disposable pytest fixtures. It does not stop or reconfigure the installed Broker/Runner services, edit machine ACLs, or modify production task/checkpoint state."
