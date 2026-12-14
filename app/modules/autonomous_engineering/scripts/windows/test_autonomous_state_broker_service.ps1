$ErrorActionPreference = "Stop"

$serviceName = "PersonalAIAssistantStateBroker"
$servicePackage = Join-Path $PSScriptRoot "bin\PersonalAIAssistant.StateBroker.exe"
$serviceHashFile = $servicePackage + ".sha256"
if (-not (Test-Path -LiteralPath $servicePackage -PathType Leaf) -or
    -not (Test-Path -LiteralPath $serviceHashFile -PathType Leaf)) {
    throw "The CI-built Windows broker package or SHA-256 manifest is missing."
}
$expectedHash = (Get-Content -LiteralPath $serviceHashFile -Raw -ErrorAction Stop).Trim()
if ($expectedHash -notmatch '^[0-9a-fA-F]{64}$') {
    throw "The CI-built Windows broker SHA-256 manifest is malformed."
}
$packageHash = (Get-FileHash -LiteralPath $servicePackage -Algorithm SHA256 -ErrorAction Stop).Hash
if (-not [string]::Equals($packageHash, $expectedHash, [StringComparison]::OrdinalIgnoreCase)) {
    throw "The CI-built Windows broker package failed SHA-256 verification."
}

function Invoke-SetupMutexProcessIntegrationTest {
    $modulePath = Join-Path $PSScriptRoot "AutonomousStateBrokerSetupLock.psm1"
    if (-not (Test-Path -LiteralPath $modulePath -PathType Leaf)) {
        throw "The production State Broker setup-lock module is missing."
    }
    Import-Module -Name $modulePath -Force -ErrorAction Stop

    $testRoot = Join-Path ([System.IO.Path]::GetTempPath()) ("StateBrokerSetupMutex-CI-" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Path $testRoot -Force | Out-Null
    $childScript = Join-Path $testRoot "mutex-child.ps1"
    $ownerThreadAssembly = Join-Path $testRoot "StateBrokerSetupMutexOwnerThreadProbe.dll"
    $holderErrorPath = Join-Path $testRoot "holder.error"
    $mutexName = "Global\PersonalAIAssistant.StateBrokerSetup.CI." + [guid]::NewGuid().ToString("N")
    $activeHost = [string](Get-Process -Id $PID -ErrorAction Stop).Path
    $anchorMutex = $null
    $proxy = $null
    $holder = $null
    $children = New-Object System.Collections.ArrayList

    $ownerThreadSource = @'
using System;
using System.IO;
using System.Threading;

public static class StateBrokerSetupMutexOwnerThreadProbe {
    public static Thread Start(string name, string signalPath, string releasePath) {
        Thread thread = new Thread(() => {
            using (Mutex mutex = new Mutex(false, name)) {
                if (!mutex.WaitOne(0)) {
                    throw new InvalidOperationException("The initial mutex ownership probe found a competing owner.");
                }
                string temporarySignal = signalPath + ".tmp";
                File.WriteAllText(temporarySignal, "held");
                File.Move(temporarySignal, signalPath);
                while (!File.Exists(releasePath)) {
                    Thread.Sleep(50);
                }
                // Deliberately do not call ReleaseMutex. Thread exit abandons ownership.
            }
        });
        thread.IsBackground = true;
        thread.Start();
        return thread;
    }
}
'@

    $childSource = @'
$ErrorActionPreference = "Stop"
trap {
    if ($env:STATE_BROKER_LOCK_ERROR) {
        [System.IO.File]::WriteAllText($env:STATE_BROKER_LOCK_ERROR, ($_ | Out-String))
    }
    exit 1
}
$modulePath = $env:STATE_BROKER_LOCK_MODULE
Import-Module -Name $modulePath -Force -ErrorAction Stop

switch ($env:STATE_BROKER_LOCK_MODE) {
    "proxy" {
        # This process models the non-elevated parent. It launches the
        # elevated child and then remains independently terminable.
        $env:STATE_BROKER_LOCK_MODE = "holder"
        $hostPath = [string](Get-Process -Id $PID -ErrorAction Stop).Path
        $arguments = '-NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' + $env:STATE_BROKER_LOCK_SCRIPT + '"'
        $proxyErrorPath = $env:STATE_BROKER_LOCK_ERROR
        try {
            $env:STATE_BROKER_LOCK_ERROR = $env:STATE_BROKER_LOCK_HOLDER_ERROR
            $child = Start-Process -FilePath $hostPath -ArgumentList $arguments -PassThru -WindowStyle Hidden
        } finally {
            $env:STATE_BROKER_LOCK_ERROR = $proxyErrorPath
        }
        $pidSignal = $env:STATE_BROKER_LOCK_CHILD_PID_SIGNAL
        [System.IO.File]::WriteAllText($pidSignal + ".tmp", [string]$child.Id)
        [System.IO.File]::Move($pidSignal + ".tmp", $pidSignal)
        while ($true) { Start-Sleep -Milliseconds 250 }
    }
    "holder" {
        Add-Type -LiteralPath $env:STATE_BROKER_LOCK_OWNER_ASSEMBLY -ErrorAction Stop
        $thread = [StateBrokerSetupMutexOwnerThreadProbe]::Start(
            $env:STATE_BROKER_LOCK_NAME,
            $env:STATE_BROKER_LOCK_SIGNAL,
            $env:STATE_BROKER_LOCK_RELEASE
        )
        while ($thread.IsAlive) { Start-Sleep -Milliseconds 50 }
        [System.IO.File]::WriteAllText($env:STATE_BROKER_LOCK_THREAD_EXITED, "exited")
        while (-not (Test-Path -LiteralPath $env:STATE_BROKER_LOCK_STOP)) {
            Start-Sleep -Milliseconds 100
        }
    }
    "busy" {
        $lock = $null
        try {
            $lock = Enter-AutonomousStateBrokerSetupMutex -Name $env:STATE_BROKER_LOCK_NAME -MarkerRegistrySubKey $env:STATE_BROKER_LOCK_MARKER_KEY
        } catch {
            if ($_.Exception.Message -notmatch "already running") { throw }
            [System.IO.File]::WriteAllText($env:STATE_BROKER_LOCK_SIGNAL, "busy")
        }
        if ($null -ne $lock) {
            try {
                [System.IO.File]::WriteAllText($env:STATE_BROKER_LOCK_SIGNAL, "acquired")
            } finally {
                Exit-AutonomousStateBrokerSetupMutex -Lock $lock
            }
        }
    }
    "abandoned" {
        $rejected = $false
        try {
            $lock = Enter-AutonomousStateBrokerSetupMutex -Name $env:STATE_BROKER_LOCK_NAME -MarkerRegistrySubKey $env:STATE_BROKER_LOCK_MARKER_KEY
            Exit-AutonomousStateBrokerSetupMutex -Lock $lock
        } catch {
            if ($_.Exception.Message -notmatch "A protected recovery marker was recorded") { throw }
            $rejected = $true
        }
        if (-not $rejected -or -not (Test-AutonomousStateBrokerSetupRecoveryMarker -RegistrySubKey $env:STATE_BROKER_LOCK_MARKER_KEY)) {
            throw "The abandoned mutex was not converted into a durable fail-closed recovery marker."
        }
        $sameSessionReentryRejected = $false
        try {
            $reentrant = Enter-AutonomousStateBrokerSetupMutex -Name $env:STATE_BROKER_LOCK_NAME -MarkerRegistrySubKey $env:STATE_BROKER_LOCK_MARKER_KEY
            Exit-AutonomousStateBrokerSetupMutex -Lock $reentrant
            throw "The same PowerShell process bypassed the abandoned-setup recovery marker."
        } catch {
            if ($_.Exception.Message -notmatch "unacknowledged recovery marker") { throw }
            $sameSessionReentryRejected = $true
        }
        if (-not $sameSessionReentryRejected) {
            throw "The same-session recovery marker did not block recursive mutex re-entry."
        }
        [System.IO.File]::WriteAllText($env:STATE_BROKER_LOCK_SIGNAL, "abandoned")
    }
    "blocked" {
        try {
            $lock = Enter-AutonomousStateBrokerSetupMutex -Name $env:STATE_BROKER_LOCK_NAME -MarkerRegistrySubKey $env:STATE_BROKER_LOCK_MARKER_KEY
            Exit-AutonomousStateBrokerSetupMutex -Lock $lock
            throw "A second invocation bypassed the persisted recovery marker."
        } catch {
            if ($_.Exception.Message -notmatch "unacknowledged recovery marker") { throw }
            [System.IO.File]::WriteAllText($env:STATE_BROKER_LOCK_SIGNAL, "blocked")
        }
    }
    "process-blocked" {
        $env:AUTONOMOUS_STATE_BROKER_SETUP_RECOVERY_BLOCKED = "true"
        try {
            $lock = Enter-AutonomousStateBrokerSetupMutex -Name $env:STATE_BROKER_LOCK_NAME -MarkerRegistrySubKey $env:STATE_BROKER_LOCK_MARKER_KEY
            Exit-AutonomousStateBrokerSetupMutex -Lock $lock
            throw "The process-scoped recovery fallback did not block setup."
        } catch {
            if ($_.Exception.Message -notmatch "unacknowledged recovery marker") { throw }
            [System.IO.File]::WriteAllText($env:STATE_BROKER_LOCK_SIGNAL, "process-blocked")
        }
    }
    "process-recover-wrong-thread" {
        $env:AUTONOMOUS_STATE_BROKER_SETUP_RECOVERY_BLOCKED = "true"
        try {
            $lock = Enter-AutonomousStateBrokerSetupMutex -Name $env:STATE_BROKER_LOCK_NAME -MarkerRegistrySubKey $env:STATE_BROKER_LOCK_MARKER_KEY -AcknowledgeAbandoned
            Exit-AutonomousStateBrokerSetupMutex -Lock $lock
            throw "An inherited process recovery flag was incorrectly treated as mutex ownership."
        } catch {
            if ($_.Exception.Message -notmatch "this thread does not own the retained setup mutex") { throw }
            [System.IO.File]::WriteAllText($env:STATE_BROKER_LOCK_SIGNAL, "wrong-thread-rejected")
        }
    }
    "process-recover" {
        $staleMutex = [System.Threading.Mutex]::new($false, $env:STATE_BROKER_LOCK_NAME)
        try {
            if (-not $staleMutex.WaitOne(0)) { throw "Could not create the retained same-thread mutex ownership probe." }
            $env:AUTONOMOUS_STATE_BROKER_SETUP_RECOVERY_BLOCKED = "true"
            $lock = Enter-AutonomousStateBrokerSetupMutex -Name $env:STATE_BROKER_LOCK_NAME -MarkerRegistrySubKey $env:STATE_BROKER_LOCK_MARKER_KEY -AcknowledgeAbandoned
            if (-not $lock.Acquired -or $lock.Abandoned -or $lock.RecoveryMarkerPresent) {
                throw "Explicit recovery did not release and reacquire the retained same-session mutex cleanly."
            }
            Exit-AutonomousStateBrokerSetupMutex -Lock $lock
            $probe = [System.Threading.Mutex]::new($false, $env:STATE_BROKER_LOCK_NAME)
            try {
                if (-not $probe.WaitOne(0)) { throw "A stale recursive mutex ownership count remained after explicit recovery." }
                $probe.ReleaseMutex()
            } finally { $probe.Dispose() }
            Remove-Item Env:AUTONOMOUS_STATE_BROKER_SETUP_RECOVERY_BLOCKED -ErrorAction SilentlyContinue
            [System.IO.File]::WriteAllText($env:STATE_BROKER_LOCK_SIGNAL, "process-recovered")
        } finally { $staleMutex.Dispose() }
    }
    "acknowledge" {
        $lock = Enter-AutonomousStateBrokerSetupMutex -Name $env:STATE_BROKER_LOCK_NAME -MarkerRegistrySubKey $env:STATE_BROKER_LOCK_MARKER_KEY -AcknowledgeAbandoned
        if (-not $lock.Acquired -or $lock.Abandoned -or -not $lock.RecoveryMarkerPresent) {
            throw "Explicit acknowledgement did not acquire the clean mutex with the persisted recovery marker."
        }
        Exit-AutonomousStateBrokerSetupMutex -Lock $lock
        Clear-AutonomousStateBrokerSetupRecoveryMarker -RegistrySubKey $env:STATE_BROKER_LOCK_MARKER_KEY
        if (Test-AutonomousStateBrokerSetupRecoveryMarker -RegistrySubKey $env:STATE_BROKER_LOCK_MARKER_KEY) {
            throw "Explicit acknowledgement did not clear the recovery marker after successful validation."
        }
        [System.IO.File]::WriteAllText($env:STATE_BROKER_LOCK_SIGNAL, "acknowledged")
    }
    default {
        throw "Unknown State Broker mutex integration-test mode."
    }
}
'@
    [System.IO.File]::WriteAllText($childScript, $childSource, [System.Text.UTF8Encoding]::new($false))

    $environmentNames = @(
        "STATE_BROKER_LOCK_MODULE",
        "STATE_BROKER_LOCK_SCRIPT",
        "STATE_BROKER_LOCK_OWNER_ASSEMBLY",
        "STATE_BROKER_LOCK_ERROR",
        "STATE_BROKER_LOCK_HOLDER_ERROR",
        "STATE_BROKER_LOCK_NAME",
        "STATE_BROKER_LOCK_MODE",
        "STATE_BROKER_LOCK_SIGNAL",
        "STATE_BROKER_LOCK_RELEASE",
        "STATE_BROKER_LOCK_STOP",
        "STATE_BROKER_LOCK_THREAD_EXITED",
        "STATE_BROKER_LOCK_CHILD_PID_SIGNAL",
        "STATE_BROKER_LOCK_MARKER_KEY",
        "AUTONOMOUS_STATE_BROKER_SETUP_RECOVERY_BLOCKED"
    )
    $previousEnvironment = @{}
    foreach ($name in $environmentNames) {
        $previousEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, "Process")
    }

    function Start-SetupMutexTestChild {
        param([string]$Mode, [string]$SignalPath)
        $env:STATE_BROKER_LOCK_MODE = $Mode
        $env:STATE_BROKER_LOCK_SIGNAL = $SignalPath
        $arguments = '-NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' + $childScript + '"'
        $env:STATE_BROKER_LOCK_ERROR = Join-Path $testRoot ($Mode + ".error")
        $process = Start-Process -FilePath $activeHost -ArgumentList $arguments -PassThru -WindowStyle Hidden
        [void]$children.Add($process)
        # Keep the process handle open so Windows PowerShell Desktop can read
        # the exit code even when the child terminates immediately.
        [void]$process.Handle
        return $process
    }

    function Write-SetupMutexTestDiagnostics {
        param([string]$ErrorPath)
        if (Test-Path -LiteralPath $ErrorPath -PathType Leaf) {
            $diagnostics = Get-Content -LiteralPath $ErrorPath -Tail 20 -ErrorAction SilentlyContinue
            if ($diagnostics) { Write-Host ($diagnostics -join [Environment]::NewLine) }
        }
    }

    function Wait-SetupMutexTestSignal {
        param(
            [System.Diagnostics.Process]$Process,
            [string]$SignalPath,
            [string]$Phase,
            [string]$ErrorPath
        )
        $timer = [System.Diagnostics.Stopwatch]::StartNew()
        while ($timer.Elapsed.TotalSeconds -lt 15) {
            $Process.Refresh()
            if ($Process.HasExited) { break }
            if (Test-Path -LiteralPath $SignalPath -PathType Leaf) { return }
            Start-Sleep -Milliseconds 100
        }
        Write-SetupMutexTestDiagnostics -ErrorPath $ErrorPath
        if ($Process.HasExited) {
            throw "State Broker mutex test failed during ${Phase}. The child exited with code $($Process.ExitCode)."
        }
        throw "State Broker mutex test timed out during ${Phase}. Child PID: $($Process.Id)."
    }

    try {
        Remove-Item Env:AUTONOMOUS_STATE_BROKER_SETUP_RECOVERY_BLOCKED -ErrorAction SilentlyContinue
        # Compile on the coordinator so the child readiness deadline measures
        # module startup and mutex acquisition without charging for compilation.
        Add-Type -TypeDefinition $ownerThreadSource -OutputAssembly $ownerThreadAssembly -ErrorAction Stop
        $env:STATE_BROKER_LOCK_MODULE = $modulePath
        $env:STATE_BROKER_LOCK_SCRIPT = $childScript
        $env:STATE_BROKER_LOCK_OWNER_ASSEMBLY = $ownerThreadAssembly
        $env:STATE_BROKER_LOCK_HOLDER_ERROR = $holderErrorPath
        $env:STATE_BROKER_LOCK_NAME = $mutexName
        $env:STATE_BROKER_LOCK_RELEASE = Join-Path $testRoot "release-owner-thread"
        $env:STATE_BROKER_LOCK_STOP = Join-Path $testRoot "stop-holder-process"
        $env:STATE_BROKER_LOCK_THREAD_EXITED = Join-Path $testRoot "owner-thread-exited"
        $env:STATE_BROKER_LOCK_CHILD_PID_SIGNAL = Join-Path $testRoot "holder-process-id"
        $env:STATE_BROKER_LOCK_MARKER_KEY = "SOFTWARE\PersonalAIAssistant\Tests\StateBrokerSetupMutex-" + [guid]::NewGuid().ToString("N")

        # Keep a handle open in the coordinator so the named mutex object
        # remains available after the dedicated owner thread terminates.
        $anchorMutex = [System.Threading.Mutex]::new($false, $mutexName)

        $holderThreadSignal = Join-Path $testRoot "holder-thread-held"
        $proxy = Start-SetupMutexTestChild -Mode "proxy" -SignalPath $holderThreadSignal
        Wait-SetupMutexTestSignal -Process $proxy -SignalPath $env:STATE_BROKER_LOCK_CHILD_PID_SIGNAL -Phase "holder PID publication" -ErrorPath (Join-Path $testRoot "proxy.error")
        $holderId = [int][System.IO.File]::ReadAllText($env:STATE_BROKER_LOCK_CHILD_PID_SIGNAL)
        $holder = [System.Diagnostics.Process]::GetProcessById($holderId)
        [void]$holder.Handle
        Wait-SetupMutexTestSignal -Process $holder -SignalPath $holderThreadSignal -Phase "holder thread mutex acquisition" -ErrorPath $holderErrorPath
        if ([System.IO.File]::ReadAllText($holderThreadSignal) -ne "held") {
            throw "The holder thread did not confirm initial mutex ownership."
        }

        # Terminate only the launching parent. The elevated-child stand-in must
        # keep owning the mutex and block a third process from entering.
        Stop-Process -Id $proxy.Id -Force -ErrorAction Stop
        $proxy.WaitForExit()
        $holder.Refresh()
        if ($holder.HasExited) {
            Write-SetupMutexTestDiagnostics -ErrorPath $holderErrorPath
            throw "The mutex holder exited when its launcher was terminated (exit code $($holder.ExitCode))."
        }
        $busySignal = Join-Path $testRoot "busy.signal"
        $busy = Start-SetupMutexTestChild -Mode "busy" -SignalPath $busySignal
        if (-not $busy.WaitForExit(15000)) {
            Stop-Process -Id $busy.Id -Force -ErrorAction SilentlyContinue
            throw "The concurrent mutex rejection probe did not exit within its deadline."
        }
        $busyOutcome = if (Test-Path -LiteralPath $busySignal -PathType Leaf) {
            [System.IO.File]::ReadAllText($busySignal)
        }
        if ($busyOutcome -eq "acquired") {
            throw "A competing process entered the broker setup mutex after its launcher was terminated."
        }
        if ($busy.ExitCode -ne 0 -or $busyOutcome -ne "busy") {
            Write-SetupMutexTestDiagnostics -ErrorPath (Join-Path $testRoot "busy.error")
            throw "The competing process did not report a busy setup mutex (exit code $($busy.ExitCode), outcome '$busyOutcome')."
        }
        $holder.Refresh()
        if ($holder.HasExited) {
            Write-SetupMutexTestDiagnostics -ErrorPath $holderErrorPath
            throw "The mutex holder exited during the competing-process probe (exit code $($holder.ExitCode))."
        }

        # Let only the dedicated .NET owner thread exit. The holder process
        # remains alive, reproducing an abandoned mutex without terminating it.
        [System.IO.File]::WriteAllText($env:STATE_BROKER_LOCK_RELEASE, "exit")
        $threadExitedSignal = $env:STATE_BROKER_LOCK_THREAD_EXITED
        $holderSignalWait = [System.Diagnostics.Stopwatch]::StartNew()
        while ($holderSignalWait.Elapsed.TotalSeconds -lt 15) {
            $holder.Refresh()
            if (Test-Path -LiteralPath $threadExitedSignal -PathType Leaf) { break }
            if ($holder.HasExited) { throw "The holder process exited before its mutex owner thread." }
            Start-Sleep -Milliseconds 100
        }
        if (-not (Test-Path -LiteralPath $threadExitedSignal -PathType Leaf)) {
            throw "The dedicated mutex owner thread did not exit within its deadline."
        }
        if ($holder.HasExited) {
            throw "The holder PowerShell process must remain alive after its mutex owner thread exits."
        }

        $abandonedSignal = Join-Path $testRoot "abandoned.signal"
        $abandoned = Start-SetupMutexTestChild -Mode "abandoned" -SignalPath $abandonedSignal
        if (-not $abandoned.WaitForExit(15000)) {
            Stop-Process -Id $abandoned.Id -Force -ErrorAction SilentlyContinue
            throw "The abandoned-owner probe did not exit within its deadline."
        }
        if ($abandoned.ExitCode -ne 0 -or
            -not (Test-Path -LiteralPath $abandonedSignal -PathType Leaf) -or
            [System.IO.File]::ReadAllText($abandonedSignal) -ne "abandoned") {
            throw "The production setup-lock module did not persist a recovery marker after an abandoned mutex."
        }

        $blockedSignal = Join-Path $testRoot "blocked.signal"
        $blocked = Start-SetupMutexTestChild -Mode "blocked" -SignalPath $blockedSignal
        if (-not $blocked.WaitForExit(15000)) {
            Stop-Process -Id $blocked.Id -Force -ErrorAction SilentlyContinue
            throw "The unacknowledged recovery-marker probe did not exit within its deadline."
        }
        if ($blocked.ExitCode -ne 0 -or
            -not (Test-Path -LiteralPath $blockedSignal -PathType Leaf) -or
            [System.IO.File]::ReadAllText($blockedSignal) -ne "blocked") {
            throw "A subsequent invocation bypassed the persisted abandoned-setup marker."
        }

        $acknowledgedSignal = Join-Path $testRoot "acknowledged.signal"
        $acknowledged = Start-SetupMutexTestChild -Mode "acknowledge" -SignalPath $acknowledgedSignal
        if (-not $acknowledged.WaitForExit(15000)) {
            Stop-Process -Id $acknowledged.Id -Force -ErrorAction SilentlyContinue
            throw "The explicit abandoned-mutex acknowledgement probe did not exit within its deadline."
        }
        if ($acknowledged.ExitCode -ne 0 -or
            -not (Test-Path -LiteralPath $acknowledgedSignal -PathType Leaf) -or
            [System.IO.File]::ReadAllText($acknowledgedSignal) -ne "acknowledged") {
            throw "Explicit acknowledgement did not release the abandoned setup mutex."
        }

        $processBlockedSignal = Join-Path $testRoot "process-blocked.signal"
        $processBlocked = Start-SetupMutexTestChild -Mode "process-blocked" -SignalPath $processBlockedSignal
        if (-not $processBlocked.WaitForExit(15000)) {
            Stop-Process -Id $processBlocked.Id -Force -ErrorAction SilentlyContinue
            throw "The process-scoped recovery fallback probe did not exit within its deadline."
        }
        if ($processBlocked.ExitCode -ne 0 -or
            -not (Test-Path -LiteralPath $processBlockedSignal -PathType Leaf) -or
            [System.IO.File]::ReadAllText($processBlockedSignal) -ne "process-blocked") {
            throw "The process-scoped recovery fallback did not fail closed."
        }

        $processRecoveredSignal = Join-Path $testRoot "process-recovered.signal"
        $processRecovered = Start-SetupMutexTestChild -Mode "process-recover" -SignalPath $processRecoveredSignal
        if (-not $processRecovered.WaitForExit(15000)) {
            Stop-Process -Id $processRecovered.Id -Force -ErrorAction SilentlyContinue
            throw "The same-session recovery ownership probe did not exit within its deadline."
        }
        if ($processRecovered.ExitCode -ne 0 -or
            -not (Test-Path -LiteralPath $processRecoveredSignal -PathType Leaf) -or
            [System.IO.File]::ReadAllText($processRecoveredSignal) -ne "process-recovered") {
            throw "Explicit recovery left stale recursive mutex ownership in the interactive process."
        }

        $wrongThreadSignal = Join-Path $testRoot "wrong-thread-rejected.signal"
        $wrongThread = Start-SetupMutexTestChild -Mode "process-recover-wrong-thread" -SignalPath $wrongThreadSignal
        if (-not $wrongThread.WaitForExit(15000)) {
            Stop-Process -Id $wrongThread.Id -Force -ErrorAction SilentlyContinue
            throw "The inherited recovery-flag ownership probe did not exit within its deadline."
        }
        if ($wrongThread.ExitCode -ne 0 -or
            -not (Test-Path -LiteralPath $wrongThreadSignal -PathType Leaf) -or
            [System.IO.File]::ReadAllText($wrongThreadSignal) -ne "wrong-thread-rejected") {
            throw "An inherited recovery flag incorrectly authorized a different process/thread."
        }

        $reacquired = Enter-AutonomousStateBrokerSetupMutex -Name $mutexName -MarkerRegistrySubKey $env:STATE_BROKER_LOCK_MARKER_KEY
        try {
            if (-not $reacquired.Acquired -or $reacquired.Abandoned -or $reacquired.RecoveryMarkerPresent) {
                throw "The setup mutex and recovery marker were not cleanly reusable after explicit acknowledgement."
            }
        } finally {
            Exit-AutonomousStateBrokerSetupMutex -Lock $reacquired
        }

        Write-Host "Windows cross-process setup mutex, parent termination, child ownership, durable abandoned-owner marker, same-process re-entry rejection, explicit acknowledgement, and lock reuse passed."
    } finally {
        if ($null -ne $holder -and -not $holder.HasExited) {
            [System.IO.File]::WriteAllText($env:STATE_BROKER_LOCK_STOP, "stop")
            if (-not $holder.WaitForExit(5000)) {
                Stop-Process -Id $holder.Id -Force -ErrorAction SilentlyContinue
            }
        }
        foreach ($child in $children) {
            $child.Refresh()
            if (-not $child.HasExited) {
                Stop-Process -Id $child.Id -Force -ErrorAction SilentlyContinue
                try { $child.WaitForExit() } catch {}
            }
        }
        if ($null -ne $anchorMutex) { $anchorMutex.Dispose() }
        if (-not [string]::IsNullOrWhiteSpace($env:STATE_BROKER_LOCK_MARKER_KEY)) {
            Clear-AutonomousStateBrokerSetupRecoveryMarker -RegistrySubKey $env:STATE_BROKER_LOCK_MARKER_KEY
            $markerView = [Microsoft.Win32.RegistryView]::Default
            if ([Environment]::Is64BitOperatingSystem) { $markerView = [Microsoft.Win32.RegistryView]::Registry64 }
            $markerBase = [Microsoft.Win32.RegistryKey]::OpenBaseKey([Microsoft.Win32.RegistryHive]::LocalMachine, $markerView)
            try {
                $markerParent = $markerBase.OpenSubKey("SOFTWARE\PersonalAIAssistant\Tests", $true)
                if ($null -ne $markerParent) {
                    try { $markerParent.DeleteSubKey((Split-Path -Leaf $env:STATE_BROKER_LOCK_MARKER_KEY), $false) } finally { $markerParent.Dispose() }
                }
            } finally { $markerBase.Dispose() }
        }
        foreach ($name in $environmentNames) {
            [Environment]::SetEnvironmentVariable($name, $previousEnvironment[$name], "Process")
        }
        Remove-Item -LiteralPath $testRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}

Invoke-SetupMutexProcessIntegrationTest

$serviceRoot = Join-Path $env:ProgramData "PersonalAIAssistant\StateBroker-CI"
$serviceExe = Join-Path $serviceRoot "PersonalAIAssistant.StateBroker.exe"
$stateRoot = Join-Path $env:ProgramData ("PersonalAIAssistant\Broker-CI-" + [guid]::NewGuid().ToString("N"))
$oldMachineStatePath = [Environment]::GetEnvironmentVariable("AUTONOMOUS_ENGINEERING_PROGRESS_DIR", "Machine")
$oldProcessStatePath = $env:AUTONOMOUS_ENGINEERING_PROGRESS_DIR
$oldDiagnosticsSetting = [Environment]::GetEnvironmentVariable("AUTONOMOUS_STATE_BROKER_DIAGNOSTICS", "Machine")
$oldMachineModifySids = [Environment]::GetEnvironmentVariable("AUTONOMOUS_ENGINEERING_STATE_MODIFY_SIDS", "Machine")
$currentSid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$brokerSid = "S-1-5-19"
$serviceCreated = $false

try {
    $existing = Get-Service -Name $serviceName -ErrorAction SilentlyContinue
    if ($existing) {
        if ($existing.Status -eq "Running") { Stop-Service -Name $serviceName -Force -ErrorAction Stop }
        sc.exe delete $serviceName | Out-Null
        Start-Sleep -Seconds 2
        if (Get-Service -Name $serviceName -ErrorAction SilentlyContinue) {
            throw "A previous state broker service instance could not be removed."
        }
    }

    New-Item -ItemType Directory -Path $serviceRoot, $stateRoot, (Join-Path $stateRoot "run-diagnostics") -Force | Out-Null
    Copy-Item -LiteralPath $servicePackage -Destination $serviceExe -Force
    $stagedHash = (Get-FileHash -LiteralPath $serviceExe -Algorithm SHA256 -ErrorAction Stop).Hash
    if (-not [string]::Equals($stagedHash, $expectedHash, [StringComparison]::OrdinalIgnoreCase)) {
        throw "The staged CI broker binary failed SHA-256 verification."
    }
    & icacls.exe $serviceRoot /grant:r "*$($brokerSid):(OI)(CI)RX" /T /C /Q | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Could not grant LocalService read/execute access to the test service binary." }
    [Environment]::SetEnvironmentVariable("AUTONOMOUS_ENGINEERING_PROGRESS_DIR", $stateRoot, "Machine")
    [Environment]::SetEnvironmentVariable(
        "AUTONOMOUS_ENGINEERING_STATE_MODIFY_SIDS",
        (@($currentSid, $brokerSid) | Select-Object -Unique | Sort-Object) -join ";",
        "Machine"
    )
    $env:AUTONOMOUS_ENGINEERING_PROGRESS_DIR = $stateRoot
    [Environment]::SetEnvironmentVariable("AUTONOMOUS_STATE_BROKER_DIAGNOSTICS", "1", "Machine")

    $current = @{
        schema_version = 1
        run_id = "12345"
        run_attempt = "1"
        status = "running"
        phase_label = "CI live broker pipe test"
        activity = "Verifying the real Windows named-pipe client"
        percent = 42
        updated_at = "2026-11-17T00:00:00Z"
    }
    $baseline = @{
        date = "2026-11-17"
        engineering_percent = 42
        overall_percent = 31
        sha = "0123456789012345678901234567890123456789"
    }
    [System.IO.File]::WriteAllText(
        (Join-Path $stateRoot "current.json"),
        (ConvertTo-Json -InputObject $current -Compress),
        [System.Text.UTF8Encoding]::new($false)
    )
    [System.IO.File]::WriteAllText(
        (Join-Path $stateRoot "scorecard-baseline.json"),
        (ConvertTo-Json -InputObject $baseline -Compress),
        [System.Text.UTF8Encoding]::new($false)
    )
    [System.IO.File]::WriteAllText(
        (Join-Path $stateRoot "history.jsonl"),
        '{"type":"project_snapshot","date":"2026-11-17","engineering_percent":42,"overall_percent":31,"recorded_at":"2026-11-17T00:00:00Z"}' + [Environment]::NewLine,
        [System.Text.UTF8Encoding]::new($false)
    )
    [System.IO.File]::WriteAllText(
        (Join-Path $stateRoot "events.jsonl"),
        '{"type":"progress_event","updated_at":"2026-11-17T00:00:00Z","phase_label":"CI","activity":"Pipe test","percent":42,"status":"running"}' + [Environment]::NewLine,
        [System.Text.UTF8Encoding]::new($false)
    )
    $diagnostics = @{
        schema_version = 1
        run_id = 12345
        updated_at = "2026-11-17T00:00:00Z"
        diagnostics = @(@{
            run_attempt = "1"
            task = 1
            attempt = 1
            stage = "ci"
            category = "integration"
            summary = "Live broker integration test"
            detail = "The Windows service returned diagnostics through its named pipe."
            recorded_at = "2026-11-17T00:00:00Z"
        })
    }
    [System.IO.File]::WriteAllText(
        (Join-Path (Join-Path $stateRoot "run-diagnostics") "12345.json"),
        (ConvertTo-Json -InputObject $diagnostics -Depth 10 -Compress),
        [System.Text.UTF8Encoding]::new($false)
    )

    Import-Module (Join-Path $PSScriptRoot "AutonomousWindowsIdentity.psm1") -Force

    # Reproduce a prior installation whose protected root grants no access to
    # the elevated installer. The repair must bootstrap traversal one directory
    # at a time, without recursive takeown or broadening the final ACL.
    $aclProbeRoot = Join-Path $env:ProgramData ("PersonalAIAssistant\Broker-ACL-Probe-" + [guid]::NewGuid().ToString("N"))
    $aclProbeNested = Join-Path $aclProbeRoot "nested"
    try {
        New-Item -ItemType Directory -Path $aclProbeNested -Force | Out-Null
        [System.IO.File]::WriteAllText((Join-Path $aclProbeNested "existing-state.json"), '{"preserve":true}')
        $probeAcl = Get-Acl -LiteralPath $aclProbeRoot
        $probeAcl.SetAccessRuleProtection($true, $false)
        foreach ($rule in @($probeAcl.Access)) { $probeAcl.RemoveAccessRuleSpecific($rule) }
        foreach ($sid in @("S-1-5-20", $brokerSid)) {
            $probeRule = [Security.AccessControl.FileSystemAccessRule]::new(
                [Security.Principal.SecurityIdentifier]$sid,
                [Security.AccessControl.FileSystemRights]::Modify,
                [Security.AccessControl.InheritanceFlags]::ContainerInherit -bor [Security.AccessControl.InheritanceFlags]::ObjectInherit,
                [Security.AccessControl.PropagationFlags]::None,
                [Security.AccessControl.AccessControlType]::Allow
            )
            $probeAcl.SetAccessRule($probeRule)
        }
        $probeAcl.SetOwner([Security.Principal.SecurityIdentifier]$brokerSid)
        Set-Acl -LiteralPath $aclProbeRoot -AclObject $probeAcl -ErrorAction Stop

        Set-AutonomousDirectoryTreeAcl -Path $aclProbeRoot -ModifySids @("S-1-5-20", $brokerSid) -OwnerSid $brokerSid -InstallerSid $currentSid
        $probeFinalAcl = $null
        try {
            $probeFinalAcl = Get-Acl -LiteralPath $aclProbeRoot -ErrorAction Stop
        } catch {
            if ($_.Exception.Message -notmatch "(?i)access is denied|unauthorized") { throw }
        }
        if ($probeFinalAcl) {
            $probeFinalSids = @(
                $probeFinalAcl.Access | ForEach-Object {
                    $_.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value
                } | Select-Object -Unique
            )
            if ($probeFinalSids.Count -ne 2 -or $probeFinalSids -notcontains "S-1-5-20" -or $probeFinalSids -notcontains $brokerSid) {
                throw "The protected ACL probe did not finish with exactly the requested service identities."
            }
        }
    } finally {
        $probeEntry = Get-ChildItem -LiteralPath (Split-Path -Parent $aclProbeRoot) -Force -ErrorAction SilentlyContinue |
            Where-Object { $_.Name -ieq (Split-Path -Leaf $aclProbeRoot) } |
            Select-Object -First 1
        if ($probeEntry -and $probeEntry.PSIsContainer) {
            Set-AutonomousDirectoryTreeAcl -Path $aclProbeRoot -ModifySids @($currentSid) -OwnerSid $currentSid -InstallerSid $currentSid
            $preservedProbeData = [System.IO.File]::ReadAllText((Join-Path $aclProbeNested "existing-state.json"))
            if ($preservedProbeData -ne '{"preserve":true}') {
                throw "Protected ACL repair changed existing state data."
            }
            Remove-Item -LiteralPath $aclProbeRoot -Recurse -Force -ErrorAction Stop
        }
    }

    Set-AutonomousDirectoryTreeAcl -Path $stateRoot -ModifySids @($currentSid, $brokerSid) -OwnerSid $brokerSid -InstallerSid $currentSid
    $stateAcl = Get-Acl -LiteralPath $stateRoot -ErrorAction Stop
    $stateAclSids = @(
        $stateAcl.Access | ForEach-Object {
            $_.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value
        } | Select-Object -Unique
    )
    if ($stateAclSids.Count -ne 2 -or $stateAclSids -notcontains $currentSid -or $stateAclSids -notcontains $brokerSid) {
        throw "The final shared-state ACL does not contain exactly the Runner and broker identities."
    }

    New-Service -Name $serviceName -BinaryPathName ('"' + $serviceExe + '"') -DisplayName "Personal AI Assistant State Broker CI" -StartupType Manual | Out-Null
    $serviceCreated = $true
    $sc = Get-Command sc.exe -ErrorAction Stop
    $serviceConfigOutput = & $sc.Source config $serviceName 'obj=' 'NT AUTHORITY\LocalService' 'start=' 'demand' 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw "Could not configure the test broker to run as LocalService: $($serviceConfigOutput -join ' ')"
    }
    Start-Service -Name $serviceName -ErrorAction Stop
    $service = Get-Service -Name $serviceName -ErrorAction Stop
    $service.WaitForStatus([System.ServiceProcess.ServiceControllerStatus]::Running, [TimeSpan]::FromSeconds(20))

    Import-Module (Join-Path $PSScriptRoot "AutonomousStateBroker.psm1") -Force
    try {
        $health = Invoke-AutonomousStateBroker -Method GET -Path "/v1/health/verify" -TimeoutMilliseconds 30000
    } catch {
        $diagnosticPath = Join-Path $stateRoot "service-errors.log"
        $diagnosticText = if (Test-Path -LiteralPath $diagnosticPath) {
            Get-Content -LiteralPath $diagnosticPath -Raw -ErrorAction SilentlyContinue
        } else {
            "No worker diagnostic was recorded."
        }
        throw "PowerShell could not read live broker health: $($_.Exception.Message) Worker diagnostic: $diagnosticText"
    }
    if ($health.ready -ne $true -or $health.acl_ready -ne $true -or $health.storage_ready -ne $true) {
        throw "PowerShell could not read live broker health and ACL integrity."
    }

    # Simulate an ACL drift only inside this unique disposable CI state root.
    # The broker must report unhealthy even though LocalService can still write.
    Set-AutonomousDirectoryTreeAcl -Path $stateRoot -ModifySids @(
        $currentSid, $brokerSid, "S-1-5-32-545"
    ) -OwnerSid $brokerSid -InstallerSid $currentSid
    Start-Sleep -Seconds 2
    $driftDetected = $false
    try {
        Invoke-AutonomousStateBroker -Method GET -Path "/v1/health/verify" -TimeoutMilliseconds 30000 | Out-Null
    } catch {
        if ($_.Exception.Message -match "503") {
            $driftDetected = $true
        } else {
            throw
        }
    }
    if (-not $driftDetected) {
        throw "The broker health probe did not detect an unexpected Users ACE on the state tree."
    }

    # Restore the exact service allow-list and prove that health returns to ready.
    Set-AutonomousDirectoryTreeAcl -Path $stateRoot -ModifySids @(
        $currentSid, $brokerSid
    ) -OwnerSid $brokerSid -InstallerSid $currentSid
    Start-Sleep -Seconds 2
    $repairedHealth = Invoke-AutonomousStateBroker -Method GET -Path "/v1/health/verify" -TimeoutMilliseconds 30000
    if ($repairedHealth.ready -ne $true -or $repairedHealth.acl_ready -ne $true) {
        throw "The broker did not become healthy after restoring the expected state ACL."
    }

    # A regular UI polling health request uses the short cache, but the
    # explicit startup-verification endpoint must bypass it immediately.
    $cachedDriftAcl = Get-Acl -LiteralPath $stateRoot -ErrorAction Stop
    $usersRule = [Security.AccessControl.FileSystemAccessRule]::new(
        [Security.Principal.SecurityIdentifier]"S-1-5-32-545",
        [Security.AccessControl.FileSystemRights]::Modify,
        [Security.AccessControl.InheritanceFlags]::ContainerInherit -bor [Security.AccessControl.InheritanceFlags]::ObjectInherit,
        [Security.AccessControl.PropagationFlags]::None,
        [Security.AccessControl.AccessControlType]::Allow
    )
    $cachedDriftAcl.SetAccessRule($usersRule)
    Set-Acl -LiteralPath $stateRoot -AclObject $cachedDriftAcl -ErrorAction Stop
    $cachedHealth = Invoke-AutonomousStateBroker -Method GET -Path "/v1/health" -TimeoutMilliseconds 30000
    if ($cachedHealth.ready -ne $true) {
        throw "The normal UI health endpoint did not reuse its bounded health cache."
    }
    $forcedDriftDetected = $false
    try {
        Invoke-AutonomousStateBroker -Method GET -Path "/v1/health/verify" -TimeoutMilliseconds 30000 | Out-Null
    } catch {
        if ($_.Exception.Message -match "503") {
            $forcedDriftDetected = $true
        } else {
            throw
        }
    }
    if (-not $forcedDriftDetected) {
        throw "The forced startup health endpoint did not bypass cache to detect ACL drift."
    }
    Set-AutonomousDirectoryTreeAcl -Path $stateRoot -ModifySids @(
        $currentSid, $brokerSid
    ) -OwnerSid $brokerSid -InstallerSid $currentSid
    $finalHealth = Invoke-AutonomousStateBroker -Method GET -Path "/v1/health/verify" -TimeoutMilliseconds 30000
    if ($finalHealth.ready -ne $true -or $finalHealth.acl_ready -ne $true) {
        throw "The forced health endpoint did not recover after restoring the expected ACL."
    }

    $probe = @'
from app import autonomous_engineering_state_broker as broker
from app.autonomous_engineering_state_broker import StateBrokerConflict

health = broker.request("GET", "/v1/health")
assert health.get("ready") is True, "Python named-pipe health response was not ready."
snapshot = broker.progress()
assert snapshot["storage_configured"] is True
assert snapshot["current"]["phase_label"] == "CI live broker pipe test"
assert len(snapshot["history"]) == 1
assert len(snapshot["events"]) == 1
pending = broker.pending_work()
assert pending["available"] is True and pending["blocked"] is True
assert "active_progress_run" in pending["reason"]
diagnostics = broker.diagnostics(12345)
assert diagnostics and str(diagnostics["run_id"]) == "12345"
'@
    $probe | & python -
    if ($LASTEXITCODE -ne 0) { throw "The Python named-pipe client failed its live Windows service integration test." }

    # Verify the same brokered snapshot from a distinct, non-administrator logon.
    $secondaryName = "BrokerCI" + [guid]::NewGuid().ToString("N").Substring(0, 8)
    $secondaryPassword = "Aa9!" + [guid]::NewGuid().ToString("N") + "Zz7!"
    $secondarySecurePassword = ConvertTo-SecureString $secondaryPassword -AsPlainText -Force
    $secondaryCreated = $false
    try {
        New-LocalUser -Name $secondaryName -Password $secondarySecurePassword -PasswordNeverExpires -AccountNeverExpires | Out-Null
        $secondaryCreated = $true
        $secondaryCredential = [System.Management.Automation.PSCredential]::new(
            "$env:COMPUTERNAME\$secondaryName",
            $secondarySecurePassword
        )
        & (Join-Path $PSScriptRoot "test_autonomous_state_broker.ps1") -SecondaryCredential $secondaryCredential -PythonPath (Get-Command python.exe -ErrorAction Stop).Source
    } finally {
        if ($secondaryCreated) {
            $localSecondary = Get-LocalUser -Name $secondaryName -ErrorAction SilentlyContinue
            if ($localSecondary) {
                Remove-LocalUser -InputObject $localSecondary -ErrorAction SilentlyContinue
            }
        }
    }

    # Publish a test checkpoint and verify that the protected Windows broker
    # exposes only its validated summary and refuses progress cleanup.
    $checkpointRunId = "12345"
    $checkpointTask = 1
    $checkpointStem = "worktree-checkpoint-$checkpointRunId-$checkpointTask"
    $checkpointPatch = Join-Path $stateRoot ($checkpointStem + ".patch")
    $checkpointMetadataPath = Join-Path $stateRoot ($checkpointStem + ".json")
    $checkpointIndexPath = Join-Path $stateRoot "latest-worktree-checkpoint.json"
    $privatePatchBytes = [System.Text.Encoding]::UTF8.GetBytes("private checkpoint payload; never return this from the broker")
    [System.IO.File]::WriteAllBytes($checkpointPatch, $privatePatchBytes)
    $checkpointPatchLength = (Get-Item -LiteralPath $checkpointPatch).Length
    $checkpointBaseSha = "c" * 40
    $checkpointUpdatedAt = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() / 1000.0
    $checkpointMetadata = [ordered]@{
        schema_version = 4
        run_id = $checkpointRunId
        task = $checkpointTask
        base_sha = $checkpointBaseSha
        updated_at = $checkpointUpdatedAt
        patch_bytes = $checkpointPatchLength
        watcher_pid = $null
        watcher_started_at = $null
        watcher_ready = $false
    }
    $checkpointIndex = [ordered]@{
        schema_version = 1
        active = $true
        run_id = $checkpointRunId
        task = $checkpointTask
        base_sha = $checkpointBaseSha
        updated_at = $checkpointUpdatedAt
        patch_bytes = $checkpointPatchLength
        plan_available = $false
    }
    [System.IO.File]::WriteAllText(
        $checkpointMetadataPath,
        (ConvertTo-Json -InputObject $checkpointMetadata -Depth 5 -Compress),
        [System.Text.UTF8Encoding]::new($false)
    )
    [System.IO.File]::WriteAllText(
        $checkpointIndexPath,
        (ConvertTo-Json -InputObject $checkpointIndex -Depth 5 -Compress),
        [System.Text.UTF8Encoding]::new($false)
    )
    $checkpointProbe = @'
from app import autonomous_engineering_state_broker as broker
from app.autonomous_engineering_state_broker import StateBrokerConflict

pending = broker.pending_work()
assert pending["available"] is True and pending["blocked"] is True
checkpoint = pending["checkpoint"]
assert checkpoint["available"] is True and checkpoint["verified"] is True
assert checkpoint["run_id"] == "12345" and checkpoint["task"] == 1
assert checkpoint["patch_bytes"] > 0
assert "private checkpoint payload" not in repr(pending)
assert "ProgramData" not in repr(pending)
result = broker.cleanup()
assert result["conflict"] is False
assert result["recovered_run_id"] is None
'@
    # A verified checkpoint is retained recovery material, not proof of a live
    # process. Cleanup may remove temporary telemetry but must preserve it.
    $current.status = "completed"
    [System.IO.File]::WriteAllText(
        (Join-Path $stateRoot "current.json"),
        (ConvertTo-Json -InputObject $current -Compress),
        [System.Text.UTF8Encoding]::new($false)
    )
    $checkpointProbe | & python -
    if ($LASTEXITCODE -ne 0) { throw "The Windows Broker incorrectly treated a verified checkpoint as a live execution." }
    if (-not (Test-Path -LiteralPath $checkpointPatch -PathType Leaf) -or
        -not (Test-Path -LiteralPath $checkpointMetadataPath -PathType Leaf)) {
        throw "Checkpoint bytes or metadata were modified during status/cleanup preflight."
    }

    # Deactivation must retain historical checkpoint bytes and allow safe cleanup.
    $checkpointIndex.active = $false
    [System.IO.File]::WriteAllText(
        $checkpointIndexPath,
        (ConvertTo-Json -InputObject $checkpointIndex -Depth 5 -Compress),
        [System.Text.UTF8Encoding]::new($false)
    )
    $current.status = "running"
    [System.IO.File]::WriteAllText(
        (Join-Path $stateRoot "current.json"),
        (ConvertTo-Json -InputObject $current -Compress),
        [System.Text.UTF8Encoding]::new($false)
    )
    $inactiveProbe = @'
from app import autonomous_engineering_state_broker as broker
pending = broker.pending_work()
assert pending["available"] is True and pending["blocked"] is True
assert "active_progress_run" in pending["reason"]
assert pending["checkpoint"] == {"available": False, "verified": True}
'@
    $inactiveProbe | & python -
    if ($LASTEXITCODE -ne 0) { throw "The Windows Broker did not honor the inactive checkpoint pointer." }

    # The workflow records a live progress snapshot before taking the
    # repository lock. Cleanup must fail closed even while that lock is free.
    $activeProgressProbe = @'
from app import autonomous_engineering_state_broker as broker
from app.autonomous_engineering_state_broker import StateBrokerConflict
try:
    broker.cleanup()
except StateBrokerConflict as exc:
    assert "active_progress_run" in exc.blockers
else:
    raise SystemExit("Broker cleanup ignored a live pre-lock current.json progress state.")
'@
    $activeProgressProbe | & python -
    if ($LASTEXITCODE -ne 0) { throw "The Windows Broker did not block cleanup for a live progress state." }

    $current.status = "completed"
    $current.phase_label = "CI run completed"
    [System.IO.File]::WriteAllText(
        (Join-Path $stateRoot "current.json"),
        (ConvertTo-Json -InputObject $current -Compress),
        [System.Text.UTF8Encoding]::new($false)
    )
    $completedProgressProbe = @'
from app import autonomous_engineering_state_broker as broker
pending = broker.pending_work()
assert pending["available"] is True and pending["blocked"] is False
assert pending["checkpoint"] == {"available": False, "verified": True}
'@
    $completedProgressProbe | & python -
    if ($LASTEXITCODE -ne 0) { throw "The Windows Broker did not clear the active-progress blocker for a terminal run." }

    # A non-terminal progress record whose exact owner PID has exited is
    # reconciled under all three locks. The progress record and checkpoint data
    # remain; only the progress projection changes to interrupted.
    $staleRunId = "stale-run-ci"
    $staleOwner = [ordered]@{
        schema_version = 2
        pid = 2147483647
        process_started_at = 1.0
        owner_token = ("a" * 64)
        run_id = $staleRunId
        run_attempt = "1"
        host = $env:COMPUTERNAME
        acquired_at = 1.0
    }
    $ownerBytes = [System.Text.UTF8Encoding]::new($false).GetBytes(
        (ConvertTo-Json -InputObject $staleOwner -Compress)
    )
    $lockBytes = [byte[]]::new($ownerBytes.Length + 1)
    $lockBytes[0] = [byte][char]"0"
    [Array]::Copy($ownerBytes, 0, $lockBytes, 1, $ownerBytes.Length)
    [System.IO.File]::WriteAllBytes((Join-Path $stateRoot "repository-execution.lock"), $lockBytes)
    $staleCurrent = [ordered]@{
        schema_version = 1
        run_id = $staleRunId
        run_attempt = "1"
        execution_owner_token = ("a" * 64)
        status = "running"
        phase_label = "Stopped CI run"
        activity = "The original owner process has exited"
    }
    [System.IO.File]::WriteAllText(
        (Join-Path $stateRoot "current.json"),
        (ConvertTo-Json -InputObject $staleCurrent -Compress),
        [System.Text.UTF8Encoding]::new($false)
    )
    $staleRecoveryProbe = @'
from app import autonomous_engineering_state_broker as broker
result = broker.cleanup()
assert result["conflict"] is False, result
assert result["recovered_run_id"] == "stale-run-ci"
assert result["recovery_state"] == "interrupted"
import json, os
from pathlib import Path
state = Path(os.environ["AUTONOMOUS_ENGINEERING_PROGRESS_DIR"])
current = json.loads((state / "current.json").read_text(encoding="utf-8"))
assert current["run_id"] == "stale-run-ci"
assert current["status"] == "interrupted"
assert (state / "events.jsonl").is_file()
'@
    $staleRecoveryProbe | & python -
    if ($LASTEXITCODE -ne 0) { throw "The Windows Broker did not recover a stopped non-terminal run." }

    # The broker must interoperate with the exact Python byte-range lock used
    # by the Runner, including direct pipe clients that bypass the dashboard.
    $repositoryLockScriptPath = Join-Path $env:TEMP ("broker-repository-lock-" + [guid]::NewGuid().ToString("N") + ".py")
    $repositoryLockReadyPath = Join-Path $env:TEMP ("broker-repository-lock-ready-" + [guid]::NewGuid().ToString("N") + ".txt")
    $repositoryLockScript = @'
import os, sys, time
from pathlib import Path
os.environ["AUTONOMOUS_ENGINEERING_PROGRESS_DIR"] = sys.argv[2]
sys.path.insert(0, sys.argv[3])
from scripts.autonomous_engineering_execution_lock import repository_execution_lock
try:
    with repository_execution_lock("broker-lock-ci", "1"):
        Path(sys.argv[1]).write_text("locked", encoding="utf-8")
        time.sleep(3)
    Path(sys.argv[4]).write_text("0", encoding="ascii")
except BaseException as exc:
    Path(sys.argv[4]).write_text("1:" + repr(exc), encoding="utf-8")
    raise
'@
    [System.IO.File]::WriteAllText(
        $repositoryLockScriptPath,
        $repositoryLockScript,
        [System.Text.UTF8Encoding]::new($false)
    )
    $repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..\..\..")).Path
    $pythonPath = (Get-Command python -ErrorAction Stop).Source
    $lockStdoutPath = Join-Path $env:TEMP ("broker-repository-lock-stdout-" + [guid]::NewGuid().ToString("N") + ".txt")
    $lockStderrPath = Join-Path $env:TEMP ("broker-repository-lock-stderr-" + [guid]::NewGuid().ToString("N") + ".txt")
    $lockExitStatusPath = Join-Path $env:TEMP ("broker-repository-lock-exit-" + [guid]::NewGuid().ToString("N") + ".txt")
    $lockProcess = Start-Process -FilePath $pythonPath -ArgumentList @(
        $repositoryLockScriptPath, $repositoryLockReadyPath, $stateRoot, $repoRoot, $lockExitStatusPath
    ) -PassThru -NoNewWindow -RedirectStandardOutput $lockStdoutPath -RedirectStandardError $lockStderrPath
    try {
        $lockDeadline = [DateTime]::UtcNow.AddSeconds(10)
        while (-not (Test-Path -LiteralPath $repositoryLockReadyPath) -and [DateTime]::UtcNow -lt $lockDeadline) {
            Start-Sleep -Milliseconds 50
        }
        if (-not (Test-Path -LiteralPath $repositoryLockReadyPath)) {
            throw "The Python Runner did not acquire the repository execution lock."
        }
        $repositoryLockProbe = @'
from app import autonomous_engineering_state_broker as broker
from app.autonomous_engineering_state_broker import StateBrokerConflict
try:
    broker.cleanup()
except StateBrokerConflict as exc:
    assert "repository_execution_active" in exc.blockers
else:
    raise SystemExit("Broker cleanup ignored the Python Runner repository lock.")
'@
        $repositoryLockProbe | & python -
        if ($LASTEXITCODE -ne 0) { throw "The broker did not respect the Python Runner repository lock." }
        if (-not $lockProcess.WaitForExit(10000)) {
            throw "The Python repository-lock holder timed out. stdout: $(Get-Content -LiteralPath $lockStdoutPath -Raw -ErrorAction SilentlyContinue) stderr: $(Get-Content -LiteralPath $lockStderrPath -Raw -ErrorAction SilentlyContinue)"
        }
        if (-not (Test-Path -LiteralPath $lockExitStatusPath -PathType Leaf)) {
            throw "The Python repository-lock holder exited without publishing its completion status. ProcessId: $($lockProcess.Id). stdout: $(Get-Content -LiteralPath $lockStdoutPath -Raw -ErrorAction SilentlyContinue) stderr: $(Get-Content -LiteralPath $lockStderrPath -Raw -ErrorAction SilentlyContinue)"
        }
        $lockExitStatus = Get-Content -LiteralPath $lockExitStatusPath -Raw
        if ($lockExitStatus -ne "0") {
            throw "The Python repository-lock holder failed: $lockExitStatus. stdout: $(Get-Content -LiteralPath $lockStdoutPath -Raw -ErrorAction SilentlyContinue) stderr: $(Get-Content -LiteralPath $lockStderrPath -Raw -ErrorAction SilentlyContinue)"
        }
    } finally {
        if ($lockProcess -and -not $lockProcess.HasExited) {
            Stop-Process -Id $lockProcess.Id -Force -ErrorAction SilentlyContinue
        }
        Remove-Item -LiteralPath $repositoryLockScriptPath, $repositoryLockReadyPath, $lockStdoutPath, $lockStderrPath, $lockExitStatusPath -Force -ErrorAction SilentlyContinue
    }

    # A progress writer may run before the workflow acquires the repository
    # lock. The broker must refuse cleanup while a non-cooperating writer has
    # the exact temporary file open, without deleting any other progress file.
    $progressWriterScriptPath = Join-Path $env:TEMP ("broker-progress-writer-" + [guid]::NewGuid().ToString("N") + ".py")
    $progressWriterReadyPath = Join-Path $env:TEMP ("broker-progress-writer-ready-" + [guid]::NewGuid().ToString("N") + ".txt")
    $progressWriterStatusPath = Join-Path $env:TEMP ("broker-progress-writer-status-" + [guid]::NewGuid().ToString("N") + ".txt")
    $progressWriterScript = @'
import os, sys, time
from pathlib import Path
state_root, ready_path, status_path = sys.argv[1], sys.argv[2], sys.argv[3]
try:
    with open(os.path.join(state_root, "current.json.tmp"), "w", encoding="utf-8") as stream:
        stream.write("writer-active")
        stream.flush()
        Path(ready_path).write_text("locked", encoding="utf-8")
        time.sleep(3)
    Path(status_path).write_text("0", encoding="ascii")
except BaseException as exc:
    Path(status_path).write_text("1:" + repr(exc), encoding="utf-8")
    raise
'@
    [System.IO.File]::WriteAllText(
        $progressWriterScriptPath,
        $progressWriterScript,
        [System.Text.UTF8Encoding]::new($false)
    )
    $writerProcess = Start-Process -FilePath $pythonPath -ArgumentList @(
        $progressWriterScriptPath, $stateRoot, $progressWriterReadyPath, $progressWriterStatusPath
    ) -PassThru -NoNewWindow
    try {
        $writerDeadline = [DateTime]::UtcNow.AddSeconds(10)
        while (-not (Test-Path -LiteralPath $progressWriterReadyPath) -and [DateTime]::UtcNow -lt $writerDeadline) {
            Start-Sleep -Milliseconds 50
        }
        if (-not (Test-Path -LiteralPath $progressWriterReadyPath)) {
            throw "The progress writer did not open its temporary file."
        }
        $progressWriterProbe = @'
from app import autonomous_engineering_state_broker as broker
from app.autonomous_engineering_state_broker import StateBrokerConflict
try:
    broker.cleanup()
except StateBrokerConflict as exc:
    assert "progress_writer_active" in exc.blockers
else:
    raise SystemExit("Broker cleanup raced a live progress writer.")
'@
        $progressWriterProbe | & python -
        if ($LASTEXITCODE -ne 0) { throw "The broker did not block cleanup for an active progress writer." }
        if (-not $writerProcess.WaitForExit(10000)) {
            throw "The progress writer timed out. ProcessId: $($writerProcess.Id)"
        }
        if (-not (Test-Path -LiteralPath $progressWriterStatusPath -PathType Leaf)) {
            throw "The progress writer exited without publishing its completion status. ProcessId: $($writerProcess.Id)"
        }
        $progressWriterStatus = Get-Content -LiteralPath $progressWriterStatusPath -Raw
        if ($progressWriterStatus -ne "0") {
            throw "The progress writer failed: $progressWriterStatus"
        }
    } finally {
        if ($writerProcess -and -not $writerProcess.HasExited) {
            Stop-Process -Id $writerProcess.Id -Force -ErrorAction SilentlyContinue
        }
        Remove-Item -LiteralPath $progressWriterScriptPath, $progressWriterReadyPath, $progressWriterStatusPath -Force -ErrorAction SilentlyContinue
    }

    # Cleanup must also fail while a watcher owns the store lock, even before
    # a new pointer is published.
    $checkpointLockPath = Join-Path $stateRoot "autonomous-checkpoint-store.lock"
    $checkpointLockStream = [System.IO.File]::Open(
        $checkpointLockPath,
        [System.IO.FileMode]::OpenOrCreate,
        [System.IO.FileAccess]::ReadWrite,
        [System.IO.FileShare]::ReadWrite
    )
    try {
        if ($checkpointLockStream.Length -eq 0) {
            $checkpointLockStream.WriteByte(0)
            $checkpointLockStream.Flush($true)
        }
        $checkpointLockStream.Lock(0, 1)
        $writerLockProbe = @'
from app import autonomous_engineering_state_broker as broker
from app.autonomous_engineering_state_broker import StateBrokerConflict
try:
    broker.cleanup()
except StateBrokerConflict:
    pass
else:
    raise SystemExit("Cleanup ignored an active checkpoint writer lock.")
'@
        $writerLockProbe | & python -
        if ($LASTEXITCODE -ne 0) { throw "The Windows Broker ignored an active checkpoint writer lock." }
    } finally {
        try { $checkpointLockStream.Unlock(0, 1) } catch { }
        $checkpointLockStream.Dispose()
    }

    # A completed current run without either checkpoint file is an empty
    # checkpoint state, not a malformed checkpoint.
    Remove-Item -LiteralPath $checkpointIndexPath -Force
    $emptyCurrent = [ordered]@{ run_id = "77777"; run_attempt = "1"; status = "completed" }
    [System.IO.File]::WriteAllText(
        (Join-Path $stateRoot "current.json"),
        (ConvertTo-Json -InputObject $emptyCurrent -Depth 5 -Compress),
        [System.Text.UTF8Encoding]::new($false)
    )
    $emptyLegacyProbe = @'
from app import autonomous_engineering_state_broker as broker
pending = broker.pending_work()
assert pending["available"] is True and pending["blocked"] is False
assert pending["checkpoint"] == {"available": False, "verified": True}
'@
    $emptyLegacyProbe | & python -
    if ($LASTEXITCODE -ne 0) { throw "The Windows Broker misclassified a completed run with no checkpoint." }

    # Legacy checkpoints created before the atomic index are resolved only
    # through the current run identity; no directory scan or path endpoint exists.
    $legacyCurrent = [ordered]@{ run_id = $checkpointRunId; run_attempt = "1"; status = "completed" }
    [System.IO.File]::WriteAllText(
        (Join-Path $stateRoot "current.json"),
        (ConvertTo-Json -InputObject $legacyCurrent -Depth 5 -Compress),
        [System.Text.UTF8Encoding]::new($false)
    )
    $legacyProbe = @'
from app import autonomous_engineering_state_broker as broker
from app.autonomous_engineering_state_broker import StateBrokerConflict

pending = broker.pending_work()
assert pending["blocked"] is True
assert pending["checkpoint"]["available"] is True
assert pending["checkpoint"]["verified"] is True
assert pending["checkpoint"]["run_id"] == "12345"
result = broker.cleanup()
assert result["conflict"] is False
assert result["recovered_run_id"] is None
'@
    $legacyProbe | & python -
    if ($LASTEXITCODE -ne 0) { throw "The Windows Broker did not preserve a verified legacy checkpoint during cleanup." }

    [System.IO.File]::WriteAllText(
        $checkpointIndexPath,
        (ConvertTo-Json -InputObject $checkpointIndex -Depth 5 -Compress),
        [System.Text.UTF8Encoding]::new($false)
    )

    $pendingMarker = Join-Path $stateRoot "pending-manual-task.txt"
    [System.IO.File]::WriteAllText($pendingMarker, "preserve-during-cleanup-test")
    $conflictProbe = @'
from app import autonomous_engineering_state_broker as broker
from app.autonomous_engineering_state_broker import StateBrokerConflict
try:
    broker.cleanup()
except StateBrokerConflict:
    pass
else:
    raise SystemExit("Cleanup was not blocked by the durable pending-task marker.")
'@
    $conflictProbe | & python -
    if ($LASTEXITCODE -ne 0) { throw "The broker did not fail closed when durable task state was pending." }
    if (-not (Test-Path -LiteralPath $pendingMarker -PathType Leaf)) {
        throw "The cleanup conflict test lost the durable pending-task marker."
    }

    Remove-Item -LiteralPath $pendingMarker -Force
    # The earlier successful legacy-checkpoint cleanup may already have removed
    # current.json.tmp. Create a fresh, explicit expendable fixture so this
    # assertion proves that this cleanup call removes a non-empty temp file.
    $cleanupFixturePath = Join-Path $stateRoot "scorecard-state.json.tmp"
    [System.IO.File]::WriteAllText($cleanupFixturePath, "cleanup-fixture")
    $cleanupProbe = @'
from app import autonomous_engineering_state_broker as broker
result = broker.cleanup()
assert result["conflict"] is False
assert result["cleaned"] is True
assert result["files_removed"] >= 1
'@
    $cleanupProbe | & python -
    if ($LASTEXITCODE -ne 0) { throw "The broker cleanup endpoint failed its live Windows integration test." }
    if (Test-Path -LiteralPath $cleanupFixturePath) {
        throw "The broker cleanup endpoint left the expendable temporary fixture behind."
    }
    if (-not (Test-Path -LiteralPath (Join-Path $stateRoot "current.json")) -or
        -not (Test-Path -LiteralPath (Join-Path $stateRoot "events.jsonl")) -or
        -not (Test-Path -LiteralPath (Join-Path $stateRoot "history.jsonl")) -or
        -not (Test-Path -LiteralPath (Join-Path $stateRoot "scorecard-baseline.json"))) {
        throw "The broker cleanup endpoint did not preserve progress, event, history, and baseline records."
    }
    if (-not (Test-Path -LiteralPath $checkpointPatch -PathType Leaf) -or
        -not (Test-Path -LiteralPath $checkpointMetadataPath -PathType Leaf) -or
        -not (Test-Path -LiteralPath $checkpointIndexPath -PathType Leaf)) {
        throw "The Broker cleanup endpoint removed retained checkpoint data."
    }


    # Exercise the shared pending-task lifecycle protocol against the live
    # Windows named-pipe service. Temporarily isolate the checkpoint fixture;
    # restore its exact bytes after the lifecycle test.
    $savedCheckpointPatch = [System.IO.File]::ReadAllBytes($checkpointPatch)
    $savedCheckpointMetadata = [System.IO.File]::ReadAllBytes($checkpointMetadataPath)
    $savedCheckpointIndex = [System.IO.File]::ReadAllBytes($checkpointIndexPath)
    try {
        Remove-Item -LiteralPath $checkpointPatch, $checkpointMetadataPath, $checkpointIndexPath -Force
        $taskText = "Windows broker lifecycle integration probe"
        $taskBytes = [System.Text.UTF8Encoding]::new($false).GetBytes($taskText)
        $taskHashProvider = [System.Security.Cryptography.SHA256]::Create()
        try {
            $taskHash = [BitConverter]::ToString($taskHashProvider.ComputeHash($taskBytes)).Replace("-", "").ToLowerInvariant()
        } finally {
            $taskHashProvider.Dispose()
        }
        $taskOwner = [ordered]@{
            schema_version = 2
            task_sha256 = $taskHash
            submitted_run_id = "987654"
            submitted_attempt = 1
            owner_run_id = "987654"
            owner_attempt = 1
            created_at = 1763500000.0
            claimed_at = 1763500000.0
            claim_count = 1
            lease_epoch = 1
            lease_expires_at = 1763521600.0
            source = "manual_dispatch"
        }
        [System.IO.File]::WriteAllBytes((Join-Path $stateRoot "pending-manual-task.txt"), $taskBytes)
        [System.IO.File]::WriteAllText(
            (Join-Path $stateRoot "pending-manual-task-owner.json"),
            (ConvertTo-Json -InputObject $taskOwner -Depth 5 -Compress),
            [System.Text.UTF8Encoding]::new($false)
        )
        $lifecycleProbe = @'
import hashlib
import json
import time
from pathlib import Path
from app.autonomous_engineering_state_broker import request, StateBrokerConflict

state = Path(__import__("os").environ["AUTONOMOUS_ENGINEERING_PROGRESS_DIR"])
task_path = state / "pending-manual-task.txt"
owner_only = state / "pending-manual-task-owner.json"
saved_task = task_path.read_bytes()
saved_owner = owner_only.read_bytes()
task_path.unlink()
owner_only.write_text("{}", encoding="utf-8")
try:
    request("GET", "/v1/tasks/pending")
except StateBrokerConflict as exc:
    assert "owner_metadata_without_task" in exc.blockers
else:
    raise SystemExit("Windows broker ignored orphaned pending-task owner metadata.")
finally:
    owner_only.write_bytes(saved_owner)
    task_path.write_bytes(saved_task)

pending = request("GET", "/v1/tasks/pending")
assert pending["available"] is True and len(pending["tasks"]) == 1
item = pending["tasks"][0]
assert item["status"] == "pending" and item["blocked"] is False
assert item["lease_epoch"] == 1 and item["lease_active"] is False
try:
    request("POST", "/v1/tasks/archive", body={"task_id": item["task_id"], "revision": "0" * 64})
except StateBrokerConflict as exc:
    assert "stale_revision" in exc.blockers
else:
    raise SystemExit("Windows broker accepted a stale task revision.")

owner_value = json.loads(owner_only.read_text(encoding="utf-8"))
now = time.time()
active_owner = {**owner_value, "claimed_at": now - 1, "lease_expires_at": now + 60}
owner_only.write_text(json.dumps(active_owner, sort_keys=True), encoding="utf-8")
active_item = request("GET", "/v1/tasks/pending")["tasks"][0]
assert active_item["lease_active"] is True
try:
    request("POST", "/v1/tasks/archive", body={"task_id": active_item["task_id"], "revision": active_item["revision"]})
except StateBrokerConflict as exc:
    assert "active_task_lease" in exc.blockers
else:
    raise SystemExit("Windows broker archived a task while its fencing lease was active.")
assert task_path.read_bytes() == saved_task

expired_owner = {**active_owner, "lease_expires_at": now - 0.5}
owner_only.write_text(json.dumps(expired_owner, sort_keys=True), encoding="utf-8")
item = request("GET", "/v1/tasks/pending")["tasks"][0]
assert item["lease_active"] is False

(state / "pending-autonomous-pr.json").write_text('{"number":123}', encoding="utf-8")
try:
    request("POST", "/v1/tasks/archive", body={"task_id": item["task_id"], "revision": item["revision"]})
except StateBrokerConflict as exc:
    assert "pending_pr" in exc.blockers
else:
    raise SystemExit("Windows broker archived a task with a pending PR.")
finally:
    (state / "pending-autonomous-pr.json").unlink()

archived = request("POST", "/v1/tasks/archive", body={"task_id": item["task_id"], "revision": item["revision"]})
assert archived["status"] == "archived" and archived["preserved"] is True
assert not task_path.exists()
assert not owner_only.exists()
package = state / "archived-pending-tasks" / item["task_id"]
assert (package / "task.txt").read_bytes() == b"Windows broker lifecycle integration probe"
archive_owner_path = package / "owner.json"
manifest_path = package / "manifest.json"
archived_owner = json.loads(archive_owner_path.read_text(encoding="utf-8"))
archived_now = time.time()
archived_owner["claimed_at"] = archived_now - 1
archived_owner["lease_expires_at"] = archived_now + 60
archive_owner_raw = (json.dumps(archived_owner, sort_keys=True) + "\n").encode("utf-8")
archive_owner_path.write_bytes(archive_owner_raw)
manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
manifest["owner_sha256"] = hashlib.sha256(archive_owner_raw).hexdigest()
manifest_path.write_text(json.dumps(manifest, sort_keys=True) + "\n", encoding="utf-8")

saved = request("GET", "/v1/tasks/archived")["tasks"]
assert len(saved) == 1 and saved[0]["task_id"] == item["task_id"]
assert saved[0]["status"] == "archived"
assert saved[0]["source"] == "manual_dispatch"
assert saved[0]["lease_active"] is True

restored = request("POST", "/v1/tasks/restore", body={"task_id": saved[0]["task_id"], "revision": saved[0]["revision"]})
assert restored["status"] == "restored" and restored["preserved"] is True
assert task_path.read_bytes() == b"Windows broker lifecycle integration probe"
restored_owner = json.loads(owner_only.read_text(encoding="utf-8"))
assert restored_owner["lease_epoch"] == 2
assert restored_owner["claim_count"] == 2
assert restored_owner["lease_expires_at"] <= time.time()
assert request("GET", "/v1/tasks/pending")["tasks"][0]["lease_active"] is False
assert request("GET", "/v1/tasks/archived")["tasks"][0]["status"] == "restored"
'@
        $lifecycleProbe | & python -
        if ($LASTEXITCODE -ne 0) { throw "Windows pending-task broker archive/restore integration failed." }
    } finally {
        foreach ($name in @("pending-manual-task.txt", "pending-manual-task-owner.json", "pending-autonomous-pr.json")) {
            $path = Join-Path $stateRoot $name
            if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path -Force }
        }
        [System.IO.File]::WriteAllBytes($checkpointPatch, $savedCheckpointPatch)
        [System.IO.File]::WriteAllBytes($checkpointMetadataPath, $savedCheckpointMetadata)
        [System.IO.File]::WriteAllBytes($checkpointIndexPath, $savedCheckpointIndex)
    }

    # Abruptly terminate the actual CI Windows Broker service process while a
    # durable task and verified checkpoint coexist; then restart the same
    # service against the same state root and prove both records are byte-exact.
    # The cleanup scenario deactivated this index. Start crash recovery with
    # the same verified, active checkpoint that the post-restart probe expects.
    $checkpointIndex.active = $true
    [System.IO.File]::WriteAllText(
        $checkpointIndexPath,
        (ConvertTo-Json -InputObject $checkpointIndex -Depth 5 -Compress),
        [System.Text.UTF8Encoding]::new($false)
    )
    $crashTaskPath = Join-Path $stateRoot "pending-manual-task.txt"
    $crashOwnerPath = Join-Path $stateRoot "pending-manual-task-owner.json"
    [System.IO.File]::WriteAllBytes($crashTaskPath, $taskBytes)
    [System.IO.File]::WriteAllText(
        $crashOwnerPath,
        (ConvertTo-Json -InputObject $taskOwner -Depth 5 -Compress),
        [System.Text.UTF8Encoding]::new($false)
    )
    # Hosted Windows CI runs this script with an elevated token. Files created
    # directly by that token can inherit BUILTIN\\Administrators as owner,
    # which is intentionally outside the broker's state-owner allow-list.
    # Normalize only this disposable CI state tree after all fixtures exist;
    # never broaden the production owner manifest to include Administrators.
    Stop-Service -Name $serviceName -Force -ErrorAction Stop
    (Get-Service -Name $serviceName -ErrorAction Stop).WaitForStatus(
        [System.ServiceProcess.ServiceControllerStatus]::Stopped,
        [TimeSpan]::FromSeconds(20)
    )
    Set-AutonomousDirectoryTreeAcl -Path $stateRoot -ModifySids @(
        $currentSid, $brokerSid
    ) -OwnerSid $brokerSid -InstallerSid $currentSid
    Start-Service -Name $serviceName -ErrorAction Stop
    (Get-Service -Name $serviceName -ErrorAction Stop).WaitForStatus(
        [System.ServiceProcess.ServiceControllerStatus]::Running,
        [TimeSpan]::FromSeconds(20)
    )
    $preCrashHealth = Invoke-AutonomousStateBroker -Method GET -Path "/v1/health/verify" -TimeoutMilliseconds 30000
    if ($preCrashHealth.ready -ne $true -or $preCrashHealth.storage_ready -ne $true -or $preCrashHealth.acl_ready -ne $true) {
        throw "The broker did not pass ACL health after normalizing the disposable CI fixtures."
    }

    $crashTaskBytes = [System.IO.File]::ReadAllBytes($crashTaskPath)
    $crashOwnerBytes = [System.IO.File]::ReadAllBytes($crashOwnerPath)
    $crashCheckpointBytes = [System.IO.File]::ReadAllBytes($checkpointPatch)
    $crashMetadataBytes = [System.IO.File]::ReadAllBytes($checkpointMetadataPath)
    $crashIndexBytes = [System.IO.File]::ReadAllBytes($checkpointIndexPath)

    function Test-AutonomousByteArraysEqual {
        param(
            [Parameter(Mandatory=$true)][byte[]]$Left,
            [Parameter(Mandatory=$true)][byte[]]$Right
        )
        if ($Left.Length -ne $Right.Length) { return $false }
        return [string]::Equals(
            [Convert]::ToBase64String($Left),
            [Convert]::ToBase64String($Right),
            [StringComparison]::Ordinal
        )
    }

    function Get-AutonomousStateAclOwnerInventory {
        param([Parameter(Mandatory=$true)][string]$Root)
        $items = @((Get-Item -LiteralPath $Root -Force -ErrorAction Stop))
        $items += @(Get-ChildItem -LiteralPath $Root -Force -Recurse -ErrorAction Stop)
        $inventory = foreach ($item in $items) {
            $relative = if ($item.FullName -eq $Root) {
                "."
            } else {
                $item.FullName.Substring($Root.Length).TrimStart([char]92, [char]47)
            }
            try {
                $acl = Get-Acl -LiteralPath $item.FullName -ErrorAction Stop
                $ownerSid = ([Security.Principal.NTAccount]$acl.Owner).Translate(
                    [Security.Principal.SecurityIdentifier]
                ).Value
                "$relative=$ownerSid"
            } catch {
                "$relative=<unreadable:$($_.Exception.GetType().Name)>"
            }
        }
        return @($inventory | Sort-Object)
    }

    $ownersBeforeCrash = @(Get-AutonomousStateAclOwnerInventory -Root $stateRoot)
    $allowedStateOwnerSids = @($currentSid, $brokerSid)
    $unexpectedStateOwners = @(
        $ownersBeforeCrash | Where-Object {
            $ownerSid = $_.Substring($_.LastIndexOf("=") + 1)
            $ownerSid -notin $allowedStateOwnerSids
        }
    )
    if ($unexpectedStateOwners.Count -gt 0) {
        throw "The disposable CI state tree still contains unexpected owners after ACL normalization: $($unexpectedStateOwners -join '; ')"
    }
    Write-Host ("Broker state ACL owners before forced crash: " + ($ownersBeforeCrash -join "; "))

    $serviceBeforeCrash = Get-CimInstance -ClassName Win32_Service -Filter "Name='$serviceName'" -ErrorAction Stop
    if ($serviceBeforeCrash.ProcessId -le 0) {
        throw "The Windows Broker service did not expose a running process ID for crash/restart acceptance."
    }
    Stop-Process -Id ([int]$serviceBeforeCrash.ProcessId) -Force -ErrorAction Stop
    $crashDeadline = [DateTime]::UtcNow.AddSeconds(20)
    do {
        $serviceAfterCrash = Get-Service -Name $serviceName -ErrorAction Stop
        if ($serviceAfterCrash.Status -eq [System.ServiceProcess.ServiceControllerStatus]::Stopped) { break }
        Start-Sleep -Milliseconds 100
    } while ([DateTime]::UtcNow -lt $crashDeadline)
    if ($serviceAfterCrash.Status -ne [System.ServiceProcess.ServiceControllerStatus]::Stopped) {
        throw "The broker service did not reach Stopped after forced process termination."
    }
    if (
        -not (Test-AutonomousByteArraysEqual -Left ([System.IO.File]::ReadAllBytes($crashTaskPath)) -Right $crashTaskBytes) -or
        -not (Test-AutonomousByteArraysEqual -Left ([System.IO.File]::ReadAllBytes($crashOwnerPath)) -Right $crashOwnerBytes) -or
        -not (Test-AutonomousByteArraysEqual -Left ([System.IO.File]::ReadAllBytes($checkpointPatch)) -Right $crashCheckpointBytes) -or
        -not (Test-AutonomousByteArraysEqual -Left ([System.IO.File]::ReadAllBytes($checkpointMetadataPath)) -Right $crashMetadataBytes) -or
        -not (Test-AutonomousByteArraysEqual -Left ([System.IO.File]::ReadAllBytes($checkpointIndexPath)) -Right $crashIndexBytes)
    ) {
        throw "The durable task, owner epoch, or checkpoint changed during broker process termination."
    }

    Start-Service -Name $serviceName -ErrorAction Stop
    (Get-Service -Name $serviceName -ErrorAction Stop).WaitForStatus(
        [System.ServiceProcess.ServiceControllerStatus]::Running,
        [TimeSpan]::FromSeconds(20)
    )
    try {
        $crashRestartHealth = Invoke-AutonomousStateBroker -Method GET -Path "/v1/health/verify" -TimeoutMilliseconds 30000
    } catch {
        $ownersAfterRestart = @(Get-AutonomousStateAclOwnerInventory -Root $stateRoot)
        throw (
            "The restarted Windows Broker failed its health probe: " + $_.Exception.Message +
            " ACL owner inventory before crash=[" + ($ownersBeforeCrash -join "; ") +
            "] after restart=[" + ($ownersAfterRestart -join "; ") + "]."
        )
    }
    if ($crashRestartHealth.ready -ne $true -or $crashRestartHealth.storage_ready -ne $true) {
        $ownersAfterRestart = @(Get-AutonomousStateAclOwnerInventory -Root $stateRoot)
        throw (
            "The Windows Broker did not recover to healthy state after a forced process crash. " +
            "ACL owner inventory before crash=[" + ($ownersBeforeCrash -join "; ") +
            "] after restart=[" + ($ownersAfterRestart -join "; ") + "]."
        )
    }
    if (
        -not (Test-AutonomousByteArraysEqual -Left ([System.IO.File]::ReadAllBytes($crashTaskPath)) -Right $crashTaskBytes) -or
        -not (Test-AutonomousByteArraysEqual -Left ([System.IO.File]::ReadAllBytes($crashOwnerPath)) -Right $crashOwnerBytes) -or
        -not (Test-AutonomousByteArraysEqual -Left ([System.IO.File]::ReadAllBytes($checkpointPatch)) -Right $crashCheckpointBytes) -or
        -not (Test-AutonomousByteArraysEqual -Left ([System.IO.File]::ReadAllBytes($checkpointMetadataPath)) -Right $crashMetadataBytes) -or
        -not (Test-AutonomousByteArraysEqual -Left ([System.IO.File]::ReadAllBytes($checkpointIndexPath)) -Right $crashIndexBytes)
    ) {
        throw "The Windows Broker restart changed the durable task, owner epoch, or checkpoint bytes."
    }
    $restartProbe = @'
from pathlib import Path
from app import autonomous_engineering_state_broker as broker

snapshot = broker.request("GET", "/v1/tasks/pending")
assert snapshot["available"] is True and len(snapshot["tasks"]) == 1
task = snapshot["tasks"][0]
assert task["lease_epoch"] == 1 and task["lease_active"] is False
work = broker.pending_work()
assert work["available"] is True and work["blocked"] is True
assert work["checkpoint"]["available"] is True and work["checkpoint"]["verified"] is True
assert work["checkpoint"]["run_id"] == "12345"
assert work["checkpoint"]["patch_bytes"] > 0
'@
    $restartProbe | & python -
    if ($LASTEXITCODE -ne 0) {
        throw "The restarted Windows Broker could not read the unchanged task lease and checkpoint end-to-end."
    }

    # Every worker must create its own pipe instance. Fail if any worker
    # recorded an exception, even when another worker served the sequential probes.
    $workerDiagnosticsPath = Join-Path $stateRoot "service-errors.log"
    if (Test-Path -LiteralPath $workerDiagnosticsPath -PathType Leaf) {
        $workerDiagnostics = Get-Content -LiteralPath $workerDiagnosticsPath -Raw
        if (-not [String]::IsNullOrWhiteSpace($workerDiagnostics)) {
            throw "The state broker worker loop recorded unexpected exceptions: $workerDiagnostics"
        }
    }

    Stop-Service -Name $serviceName -Force -ErrorAction Stop
    (Get-Service -Name $serviceName -ErrorAction Stop).WaitForStatus(
        [System.ServiceProcess.ServiceControllerStatus]::Stopped,
        [TimeSpan]::FromSeconds(20)
    )
    $fakeServer = [System.IO.Pipes.NamedPipeServerStream]::new(
        "PersonalAIAssistant.StateBroker.v1",
        [System.IO.Pipes.PipeDirection]::InOut,
        1,
        [System.IO.Pipes.PipeTransmissionMode]::Byte,
        [System.IO.Pipes.PipeOptions]::Asynchronous
    )
    $acceptTask = $fakeServer.WaitForConnectionAsync()
    $stopwatch = [System.Diagnostics.Stopwatch]::StartNew()
    try {
        $timeoutObserved = $false
        try {
            Invoke-AutonomousStateBroker -Method GET -Path "/v1/health/verify" -TimeoutMilliseconds 500 | Out-Null
        } catch {
            if ($_.Exception.Message -like "*timed out*") { $timeoutObserved = $true } else { throw }
        }
        if (-not $timeoutObserved) { throw "The PowerShell client did not time out when a connected peer withheld its response." }
        if ($stopwatch.Elapsed.TotalSeconds -gt 3) {
            throw "The PowerShell client exceeded its bounded response timeout."
        }
    } finally {
        $fakeServer.Dispose()
    }

    Write-Host "Live LocalService broker, Python overlapped pipe client, progress, diagnostics, pending-work conflict, safe cleanup, and PowerShell timeout tests passed."
} finally {
    $running = Get-Service -Name $serviceName -ErrorAction SilentlyContinue
    if ($running -and $running.Status -eq "Running") {
        Stop-Service -Name $serviceName -Force -ErrorAction SilentlyContinue
    }
    if ($serviceCreated -or (Get-Service -Name $serviceName -ErrorAction SilentlyContinue)) {
        sc.exe delete $serviceName | Out-Null
        Start-Sleep -Seconds 1
    }
    [Environment]::SetEnvironmentVariable(
        "AUTONOMOUS_ENGINEERING_PROGRESS_DIR",
        $oldMachineStatePath,
        "Machine"
    )
    $env:AUTONOMOUS_ENGINEERING_PROGRESS_DIR = $oldProcessStatePath
    [Environment]::SetEnvironmentVariable(
        "AUTONOMOUS_STATE_BROKER_DIAGNOSTICS",
        $oldDiagnosticsSetting,
        "Machine"
    )
    [Environment]::SetEnvironmentVariable(
        "AUTONOMOUS_ENGINEERING_STATE_MODIFY_SIDS",
        $oldMachineModifySids,
        "Machine"
    )
    foreach ($cleanupRoot in @($stateRoot, $serviceRoot)) {
        if (Test-Path -LiteralPath $cleanupRoot) {
            # These are unique, test-owned directories. The broker deliberately
            # transfers ownership to its service identity; reclaim only these
            # disposable fixtures before deleting them.
            & takeown.exe /F $cleanupRoot /R /D Y | Out-Null
            if ($LASTEXITCODE -eq 0) {
                & icacls.exe $cleanupRoot /grant:r "*$($currentSid):(OI)(CI)F" /T /C /Q | Out-Null
                if ($LASTEXITCODE -eq 0) {
                    Remove-Item -LiteralPath $cleanupRoot -Recurse -Force -ErrorAction SilentlyContinue
                } else {
                    Write-Warning "Could not restore test-runner access to disposable test directory '$cleanupRoot'."
                }
            } else {
                Write-Warning "Could not reclaim ownership of disposable test directory '$cleanupRoot'."
            }
        }
    }
}
