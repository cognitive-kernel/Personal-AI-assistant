Set-StrictMode -Version Latest

$script:WorkflowTaskLeaseSeconds = 21600.0
$script:MaximumTaskLeaseEpoch = [long]::MaxValue

function Get-AutonomousTaskDigest {
    param([Parameter(Mandatory=$true)][string]$Task)
    $cr = [string][char]13
    $lf = [string][char]10
    $normalizedTask = $Task.Replace($cr + $lf, $lf).Replace($cr, $lf)
    $shaProvider = [System.Security.Cryptography.SHA256]::Create()
    try {
        return [BitConverter]::ToString(
            $shaProvider.ComputeHash([System.Text.Encoding]::UTF8.GetBytes($normalizedTask))
        ).Replace("-", "").ToLowerInvariant()
    } finally {
        $shaProvider.Dispose()
    }
}

function Get-AutonomousTaskOwnerRecord {
    param(
        [Parameter(Mandatory=$true)][string]$Path,
        [Parameter(Mandatory=$true)][AllowEmptyString()][string]$Task
    )

    if (Test-Path -LiteralPath $Path) {
        $item = Get-Item -LiteralPath $Path -Force -ErrorAction Stop
        if ($item.PSIsContainer -or ($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint)) {
            throw "Pending task owner metadata must be a regular non-reparse file."
        }
    }
    try {
        $raw = [System.IO.File]::ReadAllText($Path, [System.Text.Encoding]::UTF8)
    } catch [System.IO.FileNotFoundException] {
        return $null
    } catch [System.IO.DirectoryNotFoundException] {
        return $null
    } catch {
        throw "Pending task owner metadata cannot be read safely. $($_.Exception.Message)"
    }
    if ([string]::IsNullOrWhiteSpace($raw)) {
        throw "Pending task owner metadata is empty."
    }
    try {
        $record = $raw | ConvertFrom-Json -ErrorAction Stop
    } catch {
        throw "Pending task owner metadata is malformed."
    }
    if ($null -eq $record -or $record -is [System.Array]) {
        throw "Pending task owner metadata must be a JSON object."
    }

    $schema = 0
    $ownerAttempt = [long]0
    $submittedAttempt = [long]0
    $claimCount = [long]0
    $createdAt = 0.0
    $claimedAt = 0.0

    if ($record.created_at -is [double] -or $record.created_at -is [int] -or $record.created_at -is [long]) {
        $createdAt = [double]$record.created_at
    }
    if ($record.claimed_at -is [double] -or $record.claimed_at -is [int] -or $record.claimed_at -is [long]) {
        $claimedAt = [double]$record.claimed_at
    }

    if (
        $record.schema_version -is [bool] -or
        -not ($record.schema_version -is [int] -or $record.schema_version -is [long]) -or
        -not [int]::TryParse([string]$record.schema_version, [ref]$schema) -or
        $schema -notin @(1, 2) -or
        -not ($record.task_sha256 -is [string]) -or
        [string]$record.task_sha256 -notmatch '^[0-9a-f]{64}$' -or
        -not ($record.owner_run_id -is [string]) -or
        [string]::IsNullOrWhiteSpace([string]$record.owner_run_id) -or
        [string]$record.owner_run_id -notmatch '^[A-Za-z0-9_.-]{1,128}$' -or
        -not ($record.submitted_run_id -is [string]) -or
        [string]::IsNullOrWhiteSpace([string]$record.submitted_run_id) -or
        [string]$record.submitted_run_id -notmatch '^[A-Za-z0-9_.-]{1,128}$' -or
        $record.owner_attempt -is [bool] -or
        -not ($record.owner_attempt -is [int] -or $record.owner_attempt -is [long]) -or
        -not [long]::TryParse([string]$record.owner_attempt, [ref]$ownerAttempt) -or
        $ownerAttempt -lt 1 -or
        $record.submitted_attempt -is [bool] -or
        -not ($record.submitted_attempt -is [int] -or $record.submitted_attempt -is [long]) -or
        -not [long]::TryParse([string]$record.submitted_attempt, [ref]$submittedAttempt) -or
        $submittedAttempt -lt 1 -or
        $record.claim_count -is [bool] -or
        -not ($record.claim_count -is [int] -or $record.claim_count -is [long]) -or
        -not [long]::TryParse([string]$record.claim_count, [ref]$claimCount) -or
        $claimCount -lt 1 -or
        $createdAt -le 0 -or [double]::IsNaN($createdAt) -or [double]::IsInfinity($createdAt) -or
        $claimedAt -le 0 -or [double]::IsNaN($claimedAt) -or [double]::IsInfinity($claimedAt) -or
        -not ($record.source -is [string]) -or
        [string]$record.source -notin @("manual_dispatch", "recovery", "legacy_migration")
    ) {
        throw "Pending task owner metadata violates schema v1/v2; preserving it."
    }
    foreach ($field in @("correlation_id", "submitted_correlation_id")) {
        $property = $record.PSObject.Properties[$field]
        if ($null -ne $property) {
            if (-not ($property.Value -is [string]) -or [string]$property.Value -notmatch '^[a-f0-9]{32}$') {
                throw "Pending task owner correlation metadata is invalid."
            }
        }
    }

    if ($schema -eq 1) {
        $leaseEpoch = $claimCount
        $leaseExpiresAt = $claimedAt + $script:WorkflowTaskLeaseSeconds
    } else {
        $leaseEpoch = [long]0
        if (
            $record.lease_epoch -is [bool] -or
            -not ($record.lease_epoch -is [int] -or $record.lease_epoch -is [long]) -or
            -not [long]::TryParse([string]$record.lease_epoch, [ref]$leaseEpoch) -or
            $leaseEpoch -lt 1 -or $leaseEpoch -gt $script:MaximumTaskLeaseEpoch -or
            $leaseEpoch -ne $claimCount -or
            -not ($record.lease_expires_at -is [double] -or $record.lease_expires_at -is [int] -or $record.lease_expires_at -is [long])
        ) {
            throw "Pending task fencing epoch or expiry violates schema v2; preserving it."
        }
        $leaseExpiresAt = [double]$record.lease_expires_at
    }
    if (
        [double]::IsNaN($leaseExpiresAt) -or [double]::IsInfinity($leaseExpiresAt) -or
        $leaseExpiresAt -lt $claimedAt -or
        $leaseExpiresAt -gt ($claimedAt + $script:WorkflowTaskLeaseSeconds + 1.0)
    ) {
        throw "Pending task lease expiry is outside its permitted window; preserving it."
    }

    if (-not [string]::IsNullOrEmpty($Task)) {
        $taskDigest = Get-AutonomousTaskDigest -Task $Task
        if ([string]$record.task_sha256 -cne $taskDigest) {
            throw "Pending task owner digest does not match the durable task; preserving both records."
        }
    }
    $record | Add-Member -NotePropertyName lease_epoch -NotePropertyValue ([long]$leaseEpoch) -Force
    $record | Add-Member -NotePropertyName lease_expires_at -NotePropertyValue ([double]$leaseExpiresAt) -Force
    return $record
}

function Repair-AutonomousTaskOwnerRecord {
    param(
        [Parameter(Mandatory=$true)][string]$Path,
        [Parameter(Mandatory=$true)][string]$Task,
        [Parameter(Mandatory=$true)][string]$RunId,
        [Parameter(Mandatory=$true)][int]$RunAttempt,
        [Parameter(Mandatory=$true)][ValidateSet("manual_dispatch", "recovery", "legacy_migration")][string]$Source
    )
    $existing = Get-AutonomousTaskOwnerRecord -Path $Path -Task $Task
    return Write-AutonomousTaskOwnerRecord -Path $Path -Task $Task -RunId $RunId -RunAttempt $RunAttempt -Source $Source -Existing $existing
}

function Repair-AutonomousPendingStateCleanup {
    param([Parameter(Mandatory=$true)][string]$StateDirectory)

    $markerPath = Join-Path $StateDirectory "pending-state-cleanup.json"
    try {
        $raw = [System.IO.File]::ReadAllText($markerPath, [System.Text.Encoding]::UTF8)
    } catch [System.IO.FileNotFoundException] {
        return $false
    } catch [System.IO.DirectoryNotFoundException] {
        return $false
    } catch {
        throw "Pending-state cleanup marker cannot be read safely. $($_.Exception.Message)"
    }
    if ([string]::IsNullOrWhiteSpace($raw)) {
        throw "Pending-state cleanup marker is empty; preserving all durable state."
    }
    try {
        $marker = $raw | ConvertFrom-Json -ErrorAction Stop
    } catch {
        throw "Pending-state cleanup marker is malformed; preserving all durable state."
    }

    $markerSchema = 0
    $markerCreatedAt = 0.0
    if ($marker.created_at -is [double] -or $marker.created_at -is [int] -or $marker.created_at -is [long]) {
        $markerCreatedAt = [double]$marker.created_at
    }
    if (
        $marker.schema_version -is [bool] -or
        -not ($marker.schema_version -is [int] -or $marker.schema_version -is [long]) -or
        -not [int]::TryParse([string]$marker.schema_version, [ref]$markerSchema) -or
        $markerSchema -notin @(1, 2) -or
        [string]$marker.operation -cne "clear_after_verified_post_merge" -or
        -not ($marker.run_id -is [string]) -or
        [string]::IsNullOrWhiteSpace([string]$marker.run_id) -or
        $markerCreatedAt -le 0 -or [double]::IsNaN($markerCreatedAt) -or [double]::IsInfinity($markerCreatedAt)
    ) {
        throw "Pending-state cleanup marker violates schema v1/v2; preserving all durable state."
    }

    $taskPath = Join-Path $StateDirectory "pending-manual-task.txt"
    $ownerPath = Join-Path $StateDirectory "pending-manual-task-owner.json"
    $prPath = Join-Path $StateDirectory "pending-autonomous-pr.json"
    $taskExists = Test-Path -LiteralPath $taskPath -PathType Leaf
    $ownerExists = Test-Path -LiteralPath $ownerPath -PathType Leaf
    $prExists = Test-Path -LiteralPath $prPath -PathType Leaf

    if ($markerSchema -eq 1) {
        if ($taskExists -or $ownerExists) {
            throw "Legacy cleanup marker cannot delete a task without an explicit fencing proof; preserving all state."
        }
    } else {
        $fence = $marker.task_owner_fence
        if ($null -eq $fence) {
            if ($null -ne $marker.owner_sha256 -or $taskExists -or $ownerExists) {
                throw "Unowned PR cleanup cannot delete task or owner metadata; preserving all state."
            }
        } else {
            $epoch = [long]0
            $ownerAttempt = [long]0
            $fenceCreatedAt = 0.0
            if ($fence.created_at -is [double] -or $fence.created_at -is [int] -or $fence.created_at -is [long]) {
                $fenceCreatedAt = [double]$fence.created_at
            }
            $fenceExpiry = 0.0
            if ($fence.lease_expires_at -is [double] -or $fence.lease_expires_at -is [int] -or $fence.lease_expires_at -is [long]) {
                $fenceExpiry = [double]$fence.lease_expires_at
            }
            if (
                -not ($fence.task_sha256 -is [string]) -or [string]$fence.task_sha256 -notmatch '^[0-9a-f]{64}$' -or
                -not ($fence.owner_run_id -is [string]) -or [string]$fence.owner_run_id -notmatch '^[A-Za-z0-9_.-]{1,128}$' -or
                $fenceCreatedAt -le 0 -or [double]::IsNaN($fenceCreatedAt) -or [double]::IsInfinity($fenceCreatedAt) -or
                $fence.lease_epoch -is [bool] -or
                -not [long]::TryParse([string]$fence.lease_epoch, [ref]$epoch) -or $epoch -lt 1 -or
                $fenceExpiry -le 0 -or [double]::IsNaN($fenceExpiry) -or [double]::IsInfinity($fenceExpiry) -or
                -not [long]::TryParse([string]$fence.owner_attempt, [ref]$ownerAttempt) -or $ownerAttempt -lt 1 -or
                -not ($marker.owner_sha256 -is [string]) -or [string]$marker.owner_sha256 -notmatch '^[0-9a-f]{64}$'
            ) {
                throw "Pending-state cleanup fencing evidence is invalid; preserving all durable state."
            }
            if ($taskExists -and -not $ownerExists) {
                throw "Cleanup found a task without its owner fence; preserving all durable state."
            }
            if ($taskExists) {
                $taskValue = [System.IO.File]::ReadAllText($taskPath, [System.Text.Encoding]::UTF8)
                if ((Get-AutonomousTaskDigest -Task $taskValue) -cne [string]$fence.task_sha256) {
                    throw "Cleanup task digest changed after authorization; preserving all durable state."
                }
            }
            if ($ownerExists) {
                $ownerBytes = [System.IO.File]::ReadAllBytes($ownerPath)
                $sha = [System.Security.Cryptography.SHA256]::Create()
                try {
                    $actualOwnerSha = [BitConverter]::ToString($sha.ComputeHash($ownerBytes)).Replace("-", "").ToLowerInvariant()
                } finally {
                    $sha.Dispose()
                }
                if ($actualOwnerSha -cne [string]$marker.owner_sha256) {
                    throw "Cleanup owner fencing record changed after authorization; preserving all durable state."
                }
                if ($taskExists) {
                    $ownerRecord = Get-AutonomousTaskOwnerRecord -Path $ownerPath -Task $taskValue
                    if (
                        [string]$ownerRecord.task_sha256 -cne [string]$fence.task_sha256 -or
                        [double]$ownerRecord.created_at -ne $fenceCreatedAt -or
                        [string]$ownerRecord.owner_run_id -cne [string]$fence.owner_run_id -or
                        [long]$ownerRecord.owner_attempt -ne $ownerAttempt -or
                        [long]$ownerRecord.lease_epoch -ne $epoch -or
                        [double]$ownerRecord.lease_expires_at -ne $fenceExpiry
                    ) {
                        throw "Cleanup owner epoch changed after authorization; preserving all durable state."
                    }
                }
            }
        }

        if ($prExists) {
            $pendingPr = Get-Content -LiteralPath $prPath -Raw -Encoding UTF8 | ConvertFrom-Json -ErrorAction Stop
            foreach ($name in @("number", "url", "head_sha", "base_sha", "branch", "run_id", "task")) {
                if ($pendingPr.$name -ne $marker.pending_pr.$name) {
                    throw "Cleanup PR ownership changed after authorization; preserving all durable state."
                }
            }
            if ($null -eq $fence) {
                if ($null -ne $pendingPr.task_owner_fence) {
                    throw "Unowned cleanup marker does not match the current PR owner fence."
                }
            } else {
                $pendingFence = $pendingPr.task_owner_fence
                if (
                    $null -eq $pendingFence -or
                    [string]$pendingFence.task_sha256 -cne [string]$fence.task_sha256 -or
                    [double]$pendingFence.created_at -ne $fenceCreatedAt -or
                    [string]$pendingFence.owner_run_id -cne [string]$fence.owner_run_id -or
                    [long]$pendingFence.owner_attempt -ne $ownerAttempt -or
                    [long]$pendingFence.lease_epoch -ne $epoch -or
                    [double]$pendingFence.lease_expires_at -ne $fenceExpiry
                ) {
                    throw "Cleanup PR owner fencing epoch changed; preserving all durable state."
                }
            }
        }
    }

    foreach ($name in @(
        "pending-autonomous-pr.json",
        "pending-manual-task.txt",
        "pending-manual-task-owner.json"
    )) {
        $path = Join-Path $StateDirectory $name
        if (Test-Path -LiteralPath $path) {
            $item = Get-Item -LiteralPath $path -Force -ErrorAction Stop
            if ($item.PSIsContainer -or ($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint)) {
                throw "Pending-state path '$name' is not a regular non-reparse file; preserving the cleanup marker."
            }
            Remove-Item -LiteralPath $path -Force -ErrorAction Stop
        }
    }
    Remove-Item -LiteralPath $markerPath -Force -ErrorAction Stop
    return $true
}

function Write-AutonomousTaskOwnerRecord {
    param(
        [Parameter(Mandatory=$true)][string]$Path,
        [Parameter(Mandatory=$true)][string]$Task,
        [Parameter(Mandatory=$true)][string]$RunId,
        [Parameter(Mandatory=$true)][int]$RunAttempt,
        [Parameter(Mandatory=$true)][ValidateSet("manual_dispatch", "recovery", "legacy_migration")][string]$Source,
        [AllowNull()][object]$Existing
    )
    if ([string]::IsNullOrWhiteSpace($Task) -or $Task.Length -gt 2000 -or $Task.IndexOf([char]0) -ge 0) {
        throw "Pending task violates the task text contract."
    }
    if ($RunId -notmatch '^[A-Za-z0-9_.-]{1,128}$' -or $RunAttempt -lt 1) {
        throw "A valid workflow run ID and positive attempt are required."
    }

    $existingRecord = $null
    if (Test-Path -LiteralPath $Path) {
        $existingRecord = Get-AutonomousTaskOwnerRecord -Path $Path -Task $Task
        if ($null -eq $existingRecord) {
            throw "Pending task owner record disappeared before the claim could be written."
        }
    } elseif ($null -ne $Existing) {
        throw "Pending task owner record disappeared before the claim could be written."
    }

    $now = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() / 1000.0
    if ($null -eq $existingRecord) {
        $record = [ordered]@{
            schema_version = 2
            task_sha256 = Get-AutonomousTaskDigest -Task $Task
            submitted_run_id = $RunId
            submitted_attempt = $RunAttempt
            owner_run_id = $RunId
            owner_attempt = $RunAttempt
            created_at = $now
            claimed_at = $now
            claim_count = [long]1
            lease_epoch = [long]1
            lease_expires_at = $now + $script:WorkflowTaskLeaseSeconds
            source = $Source
        }
    } else {
        $record = $existingRecord
        $sameOwner = (
            [string]$record.owner_run_id -ceq $RunId -and
            [long]$record.owner_attempt -eq [long]$RunAttempt
        )
        if ($sameOwner -and $now -ge [double]$record.lease_expires_at) {
            throw "The current task lease has expired; this workflow attempt cannot renew it."
        }
        if (-not $sameOwner) {
            if ([long]$record.lease_epoch -ge $script:MaximumTaskLeaseEpoch) {
                throw "Task fencing epoch exhausted; preserving the owner record."
            }
            $nextEpoch = [long]$record.lease_epoch + 1
            $record.owner_run_id = $RunId
            $record.owner_attempt = $RunAttempt
            $record.claimed_at = $now
            $record.claim_count = $nextEpoch
            $record.lease_epoch = $nextEpoch
            $record.lease_expires_at = $now + $script:WorkflowTaskLeaseSeconds
        }
        $record.schema_version = 2
    }

    $directory = Split-Path -Parent $Path
    $temporary = Join-Path $directory ("pending-manual-task-owner-" + [guid]::NewGuid().ToString("N") + ".tmp")
    $backup = $temporary + ".bak"
    try {
        $json = $record | ConvertTo-Json -Depth 5 -Compress
        [System.IO.File]::WriteAllText($temporary, $json, [System.Text.UTF8Encoding]::new($false))
        if (Test-Path -LiteralPath $Path) {
            [System.IO.File]::Replace($temporary, $Path, $backup)
        } else {
            [System.IO.File]::Move($temporary, $Path)
        }
    } finally {
        foreach ($candidate in @($temporary, $backup)) {
            if (Test-Path -LiteralPath $candidate) {
                Remove-Item -LiteralPath $candidate -Force
            }
        }
    }
    return $record
}

Export-ModuleMember -Function Get-AutonomousTaskDigest, Get-AutonomousTaskOwnerRecord, Repair-AutonomousTaskOwnerRecord, Write-AutonomousTaskOwnerRecord, Repair-AutonomousPendingStateCleanup
