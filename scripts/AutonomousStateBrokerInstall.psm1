$modulePath = Join-Path (Split-Path -Parent $PSScriptRoot) "app\modules\autonomous_engineering\scripts\windows\AutonomousStateBrokerInstall.psm1"
Import-Module -Name $modulePath -Force -Global -ErrorAction Stop
