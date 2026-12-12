$target = Join-Path (Split-Path -Parent $PSScriptRoot) "app\modules\autonomous_engineering\scripts\windows\test_autonomous_windows_crash_recovery_host.ps1"
& $target @args
if ($null -ne $LASTEXITCODE) { exit [int]$LASTEXITCODE }
