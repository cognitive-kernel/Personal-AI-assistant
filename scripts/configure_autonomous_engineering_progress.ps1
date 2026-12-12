$target = Join-Path (Split-Path -Parent $PSScriptRoot) "app\modules\autonomous_engineering\scripts\windows\configure_autonomous_engineering_progress.ps1"
& $target @args
if ($null -ne $LASTEXITCODE) { exit [int]$LASTEXITCODE }
