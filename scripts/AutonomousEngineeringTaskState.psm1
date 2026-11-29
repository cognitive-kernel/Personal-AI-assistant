Set-StrictMode -Version Latest

function Get-AutonomousTaskDigest {
    param([Parameter(Mandatory=$true)][string]$Task)
    $normalizedTask = $Task.Replace("`r`n", "`n").Replace("`r", "`n")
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
        $record = $raw | ConvertFrom-Json
    } catch {
        throw "Pending task owner metadata is malformed."
    }

    $schema = 0
    $ownerAttempt = 0
    $submittedAttempt = 0
    $claimCount = [long]0
    if (
        $record.schema_version -is [bool] -or
        -not ($record.schema_version -is [int] -or $record.schema_version -is [long]) -or
        -not [int]::TryParse([string]$record.schema_version, [ref]$schema) -or
        $schema -notin @(1, 2) -or
        -not ($record.task_sha256 -is [string]) -or
        [string]$record.task_sha256 -notmatch "^[0-9a-f]{64}$" -or
        -not ($record.owner_run_id -is [string]) -or
        [string]::IsNullOrWhiteSpace([string]$record.owner_run_id) -or
        -not ($record.submitted_run_id -is [string]) -or
        [string]::IsNullOrWhiteSpace([string]$record.submitted_run_id) -or
        -not ($record.owner_attempt -is [int] -or $record.owner_attempt -is [long]) -or
        -not [int]::TryParse([string]$record.owner_attempt, [ref]$ownerAttempt) -or
        $ownerAttempt -lt 1 -or
        -not ($record.submitted_attempt -is [int] -or $record.submitted_attempt -is [long]) -or
        -not [int]::TryParse([string]$record.submitted_attempt, [ref]$submittedAttempt) -or
        $submittedAttempt -lt 1 -or
        -not ($record.claim_count -is [int] -or $record.claim_count -is [long]) -or
        -not [long]::TryParse([string]$record.claim_count, [ref]$claimCount) -or
        $claimCount -lt 1 -or
        -not ($record.created_at -is [double] -or $record.created_at -is [int] -or $record.created_at -is [long]) -or
        [double]::IsNaN(($createdAt = [double]$record.created_at)) -or [double]::IsInfinity($createdAt) -or $createdAt -le 0 -or
        -not ($record.claimed_at -is [double] -or $record.claimed_at -is [int] -or $record.claimed_at -is [long]) -or
        [double]::IsNaN(($claimedAt = [double]$record.claimed_at)) -or [double]::IsInfinity($claimedAt) -or $claimedAt -le 0 -or
        -not ($record.source -is [string]) -or
        [string]$record.source -notin @("manual_dispatch", "recovery", "legacy_migration")
    ) {
        throw "Pending task owner metadata violates schema v$schema; preserving it."
    }

    if ($schema -eq 1) {
        $leaseEpoch = [long]$claimCount
        $leaseExpiresAt = $claimedAt + 21600.0
    } else {
        $leaseEpoch = [long]0
        if (
            $record.lease_epoch -is [bool] -or
            -not ($record.lease_epoch -is [int] -or $record.lease_epoch -is [long]) -or
            -not [long]::TryParse([string]$record.lease_epoch, [ref]$leaseEpoch) -or
            $leaseEpoch -lt 1 -or $leaseEpoch -ne $claimCount -or
            -not ($record.lease_expires_at -is [double] -or $record.lease_expires_at -is [int] -or $record.lease_expires_at -is [long])
        ) {
            throw "Pending task fencing epoch or expiry violates schema v2; preserving it."
        }
        $leaseExpiresAt = [double]$record.lease_expires_at
    }
    if (
        [double]::IsNaN($leaseExpiresAt) -or [double]::IsInfinity($leaseExpiresAt) -or
        $leaseExpiresAt -lt $claimedAt -or $leaseExpiresAt -gt ($claimedAt + 21601.0)
    ) {
        throw "Pending task lease expiry is outside its permitted window; preserving it."
    }

    foreach ($field in @("correlation_id", "submitted_correlation_id")) {
        $property = $record.PSObject.Properties[$field]
        if ($null -ne $property) {
            if (-not ($property.Value -is [string])) {
                throw "Pending task owner correlation metadata is invalid."
            }
            if (-not [regex]::IsMatch([string]$property.Value, "^[a-f0-9]{32}$")) {
                throw "Pending task owner correlation metadata is invalid."
            }
        }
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

    $existing = $null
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
    try { $marker = $raw | ConvertFrom-Json } catch {
        throw "Pending-state cleanup marker is malformed; preserving all durable state."
    }
    $markerSchema = 0
    if (
        $marker.schema_version -is [bool] -or
        -not ($marker.schema_version -is [int] -or $marker.schema_version -is [long]) -or
        -not [int]::TryParse([string]$marker.schema_version, [ref]$markerSchema) -or
        $markerSchema -notin @(1, 2) -or
        [string]$marker.operation -cne "clear_after_verified_post_merge" -or
        -not ($marker.run_id -is [string]) -or
        [string]::IsNullOrWhiteSpace([string]$marker.run_id) -or
        -not ($marker.created_at -is [double] -or $marker.created_at -is [int] -or $marker.created_at -is [long]) -or
        [double]::IsNaN(($createdAt = [double]$marker.created_at)) -or [double]::IsInfinity($createdAt) -or $createdAt -le 0
    ) {
        throw "Pending-state cleanup marker violates schema v1/v2; preserving all durable state."
    }

    if ($markerSchema -eq 2) {
        $taskPath = Join-Path $StateDirectory "pending-manual-task.txt"
        $ownerPath = Join-Path $StateDirectory "pending-manual-task-owner.json"
        $prPath = Join-Path $StateDirectory "pending-autonomous-pr.json"
        $taskExists = Test-Path -LiteralPath $taskPath -PathType Leaf
        $ownerExists = Test-Path -LiteralPath $ownerPath -PathType Leaf
        $prExists = Test-Path -LiteralPath $prPath -PathType Leaf
        $fence = $marker.task_owner_fence

        if ($null -eq $fence) {
            if ($null -ne $marker.owner_sha256 -or $taskExists -or $ownerExists) {
                throw "Unowned PR cleanup cannot delete task or owner metadata; preserving all state."
            }
        } else {
            $epoch = [long]0
            $ownerAttempt = [int]0
            if (
                -not ($fence.task_sha256 -is [string]) -or [string]$fence.task_sha256 -notmatch '^[0-9a-f]{64}$' -or
                -not ($fence.owner_run_id -is [string]) -or [string]$fence.owner_run_id -notmatch '^[A-Za-z0-9_.-]{1,128}$' -or
                -not ($fence.created_at -is [double] -or $fence.created_at -is [int] -or $fence.created_at -is [long]) -or
                [double]::IsNaN(($fenceCreatedAt = [double]$fence.created_at)) -or [double]::IsInfinity($fenceCreatedAt) -or $fenceCreatedAt -le 0 -or
                -not [int]::TryParse([string]$fence.owner_attempt, [ref]$ownerAttempt) -or $ownerAttempt -lt 1 -or
                -not [long]::TryParse([string]$fence.lease_epoch, [ref]$epoch) -or $epoch -lt 1 -or
                -not ($fence.lease_expires_at -is [double] -or $fence.lease_expires_at -is [int] -or $fence.lease_expires_at -is [long]) -or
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
                $bytes = [System.IO.File]::ReadAllBytes($ownerPath)
                $sha = [System.Security.Cryptography.SHA256]::Create()
                try {
                    $actualOwnerSha = [BitConverter]::ToString($sha.ComputeHash($bytes)).Replace("-", "").ToLowerInvariant()
                } finally { $sha.Dispose() }
                if ($actualOwnerSha -cne [string]$marker.owner_sha256) {
                    throw "Cleanup owner fencing record changed after authorization; preserving all durable state."
                }
                if ($taskExists) {
                    $ownerRecord = Get-AutonomousTaskOwnerRecord -Path $ownerPath -Task $taskValue
                    if (
                        [string]$ownerRecord.task_sha256 -cne [string]$fence.task_sha256 -or
                        [double]$ownerRecord.created_at -ne [double]$fence.created_at -or
                        [string]$ownerRecord.owner_run_id -cne [string]$fence.owner_run_id -or
                        [long]$ownerRecord.owner_attempt -ne [long]$fence.owner_attempt -or
                        [long]$ownerRecord.lease_epoch -ne $epoch -or
                        [double]$ownerRecord.lease_expires_at -ne [double]$fence.lease_expires_at
                    ) {
                        throw "Cleanup owner epoch changed after authorization; preserving all durable state."
                    }
                }
            }
        }

        if ($prExists) {
            $pendingPr = Get-Content -LiteralPath $prPath -Raw -Encoding UTF8 | ConvertFrom-Json
            foreach ($name in @("number", "url", "head_sha", "base_sha", "branch", "run_id", "task")) {
                if ($pendingPr.$name -ne $marker.pending_pr.$name) {
                    throw "Cleanup PR ownership changed after authorization; preserving all durable state."
                }
            }
            if ($null -eq $fence) {
                if ($null -ne $pendingPr.task_owner_fence) {
                    throw "Unowned cleanup marker does not match the current PR owner fence."
                }
            } elseif (
                [string]$pendingPr.task_owner_fence.task_sha256 -cne [string]$fence.task_sha256 -or
                [double]$pendingPr.task_owner_fence.created_at -ne [double]$fence.created_at -or
                [string]$pendingPr.task_owner_fence.owner_run_id -cne [string]$fence.owner_run_id -or
                [long]$pendingPr.task_owner_fence.owner_attempt -ne [long]$fence.owner_attempt -or
                [long]$pendingPr.task_owner_fence.lease_epoch -ne $epoch -or
                [double]$pendingPr.task_owner_fence.lease_expires_at -ne [double]$fence.lease_expires_at
            ) {
                throw "Cleanup PR owner fencing epoch changed; preserving all durable state."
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
            if ($item.PSIsContainer) {
                throw "Pending-state path '$name' is a directory; preserving the cleanup marker."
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
    $now = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() / 1000.0
    if ($null -eq $Existing) {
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
            lease_expires_at = $now + 21600.0
            source = $Source
        }
    } else {
        $record = $Existing
        $sameOwner = (
            [string]$record.owner_run_id -ceq $RunId -and
            [int]$record.owner_attempt -eq $RunAttempt
        )
        if ($sameOwner -and $now -ge [double]$record.lease_expires_at) {
            throw "The current task lease has expired; this workflow attempt cannot renew it."
        }
        if (-not $sameOwner) {
            if ([long]$record.lease_epoch -ge [long]::MaxValue) { throw "Task fencing epoch exhausted; preserving the owner record." }
            $nextEpoch = [long]$record.lease_epoch + 1
            if ($nextEpoch -le 0) { throw "Task fencing epoch overflow; preserving the owner record." }
            $record.owner_run_id = $RunId
            $record.owner_attempt = $RunAttempt
            $record.claimed_at = $now
            $record.claim_count = $nextEpoch
            $record.lease_epoch = $nextEpoch
            $record.lease_expires_at = $now + 21600.0
        } else {
            # Schema v1 is upgraded without renewing or extending the old lease.
            $record.lease_epoch = [long]$record.lease_epoch
            $record.lease_expires_at = [double]$record.lease_expires_at
        }
        $record.schema_version = 2
    }

    $directory = Split-Path -Parent $Path
    $temporary = Join-Path $directory ("pending-manual-task-owner-" + $RunId + "-" + $RunAttempt + ".tmp")
    try {
        $json = $record | ConvertTo-Json -Depth 5 -Compress
        [System.IO.File]::WriteAllText(
            $temporary, $json, [System.Text.UTF8Encoding]::new($false)
        )
        Move-Item -LiteralPath $temporary -Destination $Path -Force
    } finally {
        if (Test-Path -LiteralPath $temporary) {
            Remove-Item -LiteralPath $temporary -Force
        }
    }
    return $record
}
Export-ModuleMember -Function Get-AutonomousTaskDigest, Get-AutonomousTaskOwnerRecord, Repair-AutonomousTaskOwnerRecord, Write-AutonomousTaskOwnerRecord, Repair-AutonomousPendingStateCleanup

        )) {
            throw "Pending task owner correlation metadata is invalid."
        }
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

    $existing = $null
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
    try { $marker = $raw | ConvertFrom-Json } catch {
        throw "Pending-state cleanup marker is malformed; preserving all durable state."
    }
    $markerSchema = 0
    if (
        $marker.schema_version -is [bool] -or
        -not ($marker.schema_version -is [int] -or $marker.schema_version -is [long]) -or
        -not [int]::TryParse([string]$marker.schema_version, [ref]$markerSchema) -or
        $markerSchema -notin @(1, 2) -or
        [string]$marker.operation -cne "clear_after_verified_post_merge" -or
        -not ($marker.run_id -is [string]) -or
        [string]::IsNullOrWhiteSpace([string]$marker.run_id) -or
        -not ($marker.created_at -is [double] -or $marker.created_at -is [int] -or $marker.created_at -is [long]) -or
        [double]::IsNaN(($createdAt = [double]$marker.created_at)) -or [double]::IsInfinity($createdAt) -or $createdAt -le 0
    ) {
        throw "Pending-state cleanup marker violates schema v1/v2; preserving all durable state."
    }

    if ($markerSchema -eq 2) {
        $taskPath = Join-Path $StateDirectory "pending-manual-task.txt"
        $ownerPath = Join-Path $StateDirectory "pending-manual-task-owner.json"
        $prPath = Join-Path $StateDirectory "pending-autonomous-pr.json"
        $taskExists = Test-Path -LiteralPath $taskPath -PathType Leaf
        $ownerExists = Test-Path -LiteralPath $ownerPath -PathType Leaf
        $prExists = Test-Path -LiteralPath $prPath -PathType Leaf
        $fence = $marker.task_owner_fence

        if ($null -eq $fence) {
            if ($null -ne $marker.owner_sha256 -or $taskExists -or $ownerExists) {
                throw "Unowned PR cleanup cannot delete task or owner metadata; preserving all state."
            }
        } else {
            $epoch = [long]0
            $ownerAttempt = [int]0
            if (
                -not ($fence.task_sha256 -is [string]) -or [string]$fence.task_sha256 -notmatch '^[0-9a-f]{64}$' -or
                -not ($fence.owner_run_id -is [string]) -or [string]$fence.owner_run_id -notmatch '^[A-Za-z0-9_.-]{1,128}$' -or
                -not [int]::TryParse([string]$fence.owner_attempt, [ref]$ownerAttempt) -or $ownerAttempt -lt 1 -or
                -not [long]::TryParse([string]$fence.lease_epoch, [ref]$epoch) -or $epoch -lt 1 -or
                -not ($fence.lease_expires_at -is [double] -or $fence.lease_expires_at -is [int] -or $fence.lease_expires_at -is [long]) -or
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
                $bytes = [System.IO.File]::ReadAllBytes($ownerPath)
                $sha = [System.Security.Cryptography.SHA256]::Create()
                try {
                    $actualOwnerSha = [BitConverter]::ToString($sha.ComputeHash($bytes)).Replace("-", "").ToLowerInvariant()
                } finally { $sha.Dispose() }
                if ($actualOwnerSha -cne [string]$marker.owner_sha256) {
                    throw "Cleanup owner fencing record changed after authorization; preserving all durable state."
                }
                if ($taskExists) {
                    $ownerRecord = Get-AutonomousTaskOwnerRecord -Path $ownerPath -Task $taskValue
                    if (
                        [string]$ownerRecord.task_sha256 -cne [string]$fence.task_sha256 -or
                        [string]$ownerRecord.owner_run_id -cne [string]$fence.owner_run_id -or
                        [long]$ownerRecord.owner_attempt -ne [long]$fence.owner_attempt -or
                        [long]$ownerRecord.lease_epoch -ne $epoch -or
                        [double]$ownerRecord.lease_expires_at -ne [double]$fence.lease_expires_at
                    ) {
                        throw "Cleanup owner epoch changed after authorization; preserving all durable state."
                    }
                }
            }
        }

        if ($prExists) {
            $pendingPr = Get-Content -LiteralPath $prPath -Raw -Encoding UTF8 | ConvertFrom-Json
            foreach ($name in @("number", "url", "head_sha", "base_sha", "branch", "run_id", "task")) {
                if ($pendingPr.$name -ne $marker.pending_pr.$name) {
                    throw "Cleanup PR ownership changed after authorization; preserving all durable state."
                }
            }
            if ($null -eq $fence) {
                if ($null -ne $pendingPr.task_owner_fence) {
                    throw "Unowned cleanup marker does not match the current PR owner fence."
                }
            } elseif (
                [string]$pendingPr.task_owner_fence.task_sha256 -cne [string]$fence.task_sha256 -or
                [string]$pendingPr.task_owner_fence.owner_run_id -cne [string]$fence.owner_run_id -or
                [long]$pendingPr.task_owner_fence.owner_attempt -ne [long]$fence.owner_attempt -or
                [long]$pendingPr.task_owner_fence.lease_epoch -ne $epoch -or
                [double]$pendingPr.task_owner_fence.lease_expires_at -ne [double]$fence.lease_expires_at
            ) {
                throw "Cleanup PR owner fencing epoch changed; preserving all durable state."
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
            if ($item.PSIsContainer) {
                throw "Pending-state path '$name' is a directory; preserving the cleanup marker."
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
    $now = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() / 1000.0
    if ($null -eq $Existing) {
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
            lease_expires_at = $now + 21600.0
            source = $Source
        }
    } else {
        $record = $Existing
        $sameOwner = (
            [string]$record.owner_run_id -ceq $RunId -and
            [int]$record.owner_attempt -eq $RunAttempt
        )
        if ($sameOwner -and $now -ge [double]$record.lease_expires_at) {
            throw "The current task lease has expired; this workflow attempt cannot renew it."
        }
        if (-not $sameOwner) {
            if ([long]$record.lease_epoch -ge [long]::MaxValue) { throw "Task fencing epoch exhausted; preserving the owner record." }
            $nextEpoch = [long]$record.lease_epoch + 1
            if ($nextEpoch -le 0) { throw "Task fencing epoch overflow; preserving the owner record." }
            $record.owner_run_id = $RunId
            $record.owner_attempt = $RunAttempt
            $record.claimed_at = $now
            $record.claim_count = $nextEpoch
            $record.lease_epoch = $nextEpoch
            $record.lease_expires_at = $now + 21600.0
        } else {
            # Schema v1 is upgraded without renewing or extending the old lease.
            $record.lease_epoch = [long]$record.lease_epoch
            $record.lease_expires_at = [double]$record.lease_expires_at
        }
        $record.schema_version = 2
    }

    $directory = Split-Path -Parent $Path
    $temporary = Join-Path $directory ("pending-manual-task-owner-" + $RunId + "-" + $RunAttempt + ".tmp")
    try {
        $json = $record | ConvertTo-Json -Depth 5 -Compress
        [System.IO.File]::WriteAllText(
            $temporary, $json, [System.Text.UTF8Encoding]::new($false)
        )
        Move-Item -LiteralPath $temporary -Destination $Path -Force
    } finally {
        if (Test-Path -LiteralPath $temporary) {
            Remove-Item -LiteralPath $temporary -Force
        }
    }
    return $record
}
Export-ModuleMember -Function Get-AutonomousTaskDigest, Get-AutonomousTaskOwnerRecord, Repair-AutonomousTaskOwnerRecord, Write-AutonomousTaskOwnerRecord, Repair-AutonomousPendingStateCleanup
