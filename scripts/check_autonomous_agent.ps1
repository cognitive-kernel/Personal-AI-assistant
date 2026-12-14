$target = Join-Path (Split-Path -Parent $PSScriptRoot) "app\modules\autonomous_engineering\scripts\windows\check_autonomous_agent.ps1"
& $target @args
if ($null -ne $LASTEXITCODE) { exit [int]$LASTEXITCODE }
