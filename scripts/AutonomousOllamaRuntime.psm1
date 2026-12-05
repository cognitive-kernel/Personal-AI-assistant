$modulePath = Join-Path (Split-Path -Parent $PSScriptRoot) "app\modules\autonomous_engineering\scripts\windows\AutonomousOllamaRuntime.psm1"
Import-Module -Name $modulePath -Force -Global -ErrorAction Stop
