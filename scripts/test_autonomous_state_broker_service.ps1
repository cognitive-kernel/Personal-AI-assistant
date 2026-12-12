$target = Join-Path (Split-Path -Parent $PSScriptRoot) "app\modules\autonomous_engineering\scripts\windows\test_autonomous_state_broker_service.ps1"
& $target @args
if ($null -ne $LASTEXITCODE) { exit [int]$LASTEXITCODE }
