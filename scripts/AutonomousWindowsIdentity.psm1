$modulePath = Join-Path (Split-Path -Parent $PSScriptRoot) "app\modules\autonomous_engineering\scripts\windows\AutonomousWindowsIdentity.psm1"
Import-Module -Name $modulePath -Force -Global -ErrorAction Stop
