[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$Model,
    [ValidateRange(30, 900)]
    [int]$TimeoutSeconds = 600,
    [switch]$VerifyOnly
)

$ErrorActionPreference = "Stop"
$moduleScript = Join-Path $PSScriptRoot "..\app\modules\autonomous_engineering\scripts\windows\verify_ollama_context.ps1"
if (-not (Test-Path -LiteralPath $moduleScript -PathType Leaf)) {
    throw "Autonomous Engineering module script is missing: $moduleScript"
}
& $moduleScript @PSBoundParameters
if (-not $?) {
    exit 1
}
