$target = Join-Path (Split-Path -Parent $PSScriptRoot) "app\modules\autonomous_engineering\scripts\windows\ensure_autonomous_state_broker.ps1"
& $target @args
if ($null -ne $LASTEXITCODE) { exit [int]$LASTEXITCODE }
