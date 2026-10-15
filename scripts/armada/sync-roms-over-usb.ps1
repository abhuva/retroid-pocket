[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string] $SourceRoot,

    [string] $SshTarget = 'pocket6-linux',
    [string] $UsbHost = '169.254.77.1',
    [string] $RemoteRoot = '/var/home/armada/ROMs',

    [switch] $RecoverInterruptedTransfer
)

$ErrorActionPreference = 'Stop'

function Invoke-RemotePython {
    param(
        [Parameter(Mandatory = $true)] [string] $Code,
        [string] $Argument = ''
    )

    $code64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($Code))
    $command = if ($Argument) {
        "echo $code64 | base64 -d | python3 - '$Argument'"
    } else {
        "echo $code64 | base64 -d | python3 -"
    }
    $savedErrorAction = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $output = @()
    $exitCode = 1
    for ($attempt = 1; $attempt -le 5; $attempt++) {
        $output = @(& ssh.exe -o "HostName=$UsbHost" -o 'ConnectTimeout=10' `
            -o 'ServerAliveInterval=15' -o 'ServerAliveCountMax=6' `
            $SshTarget $command 2>&1)
        $exitCode = $LASTEXITCODE
        if ($exitCode -eq 0) { break }
        $diagnostic = $output -join "`n"
        $preConnectionFailure = $diagnostic -match 'connect to host .* (timed out|refused)|Connection timed out|No route to host'
        if (-not $preConnectionFailure -or $attempt -eq 5) { break }
        Write-Output ("SSH connection attempt {0}/5 failed before the remote operation; retrying." -f $attempt)
        Start-Sleep -Seconds 5
    }
    $ErrorActionPreference = $savedErrorAction
    if ($exitCode -ne 0) { throw 'A remote USB-SSH operation failed.' }
    return ($output -join "`n")
}

function Get-RemoteManifest {
    $code = @'
import hashlib
import json
from pathlib import Path

root = Path.home() / "ROMs"
rows = []
for path in sorted(root.rglob("*")):
    if not path.is_file():
        continue
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            digest.update(block)
    rows.append({
        "rel": path.relative_to(root).as_posix(),
        "size": path.stat().st_size,
        "sha256": digest.hexdigest(),
    })
print(json.dumps(rows, separators=(",", ":")))
'@
    $json = Invoke-RemotePython -Code $code
    if (-not $json) { return @() }
    # Windows PowerShell 5.1 preserves a top-level JSON array as one pipeline
    # object. Emit its members explicitly so callers receive manifest rows.
    $parsed = ConvertFrom-Json -InputObject $json
    foreach ($item in $parsed) {
        Write-Output $item
    }
}

function Get-SystemName {
    param([string] $RelativePath)
    return ($RelativePath -split '/', 2)[0].ToLowerInvariant()
}

function ConvertTo-SftpQuotedPath {
    param([string] $Path)
    $normalized = $Path.Replace('\', '/')
    if ($normalized.Contains("`n") -or $normalized.Contains("`r")) {
        throw 'A filename contains a newline and cannot be transferred safely.'
    }
    return '"' + $normalized.Replace('"', '\"') + '"'
}

$source = (Resolve-Path -LiteralPath $SourceRoot).Path.TrimEnd('\')
$sourcePrefixLength = $source.Length + 1
$files = @(Get-ChildItem -LiteralPath $source -File -Recurse -Force)
if ($files.Count -eq 0) {
    throw 'The source ROM tree is empty.'
}

Write-Output ("Hashing {0} source files without logging their names..." -f $files.Count)
$local = foreach ($file in $files) {
    $relative = $file.FullName.Substring($sourcePrefixLength).Replace('\', '/')
    [pscustomobject]@{
        Rel = $relative
        System = Get-SystemName $relative
        Size = [int64] $file.Length
        Sha256 = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        FullName = $file.FullName
    }
}

$localPaths = @{}
$localByContent = @{}
foreach ($item in $local) {
    $localPaths[$item.Rel] = $item
    $key = '{0}|{1}|{2}' -f $item.System, $item.Size, $item.Sha256
    if (-not $localByContent.ContainsKey($key)) {
        $localByContent[$key] = [Collections.ArrayList]::new()
    }
    [void] $localByContent[$key].Add($item)
}

# Preserve any unmistakably marked partial left by a previous atomic upload.
$partialCode = @'
from datetime import datetime
from pathlib import Path

root = (Path.home() / "ROMs").resolve()
partials = [p for p in root.rglob("*.rp6-usb-part") if p.is_file()]
if partials:
    backup = Path.home() / "retroid-pocket-backups" / ("rom-sync-partials-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
    for source in partials:
        relative = source.relative_to(root)
        target = backup / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        source.rename(target)
print(len(partials))
'@
$partialCount = [int] (Invoke-RemotePython -Code $partialCode)
if ($partialCount -gt 0) {
    Write-Output ("Moved {0} interrupted temporary upload(s) to a recoverable Armada backup." -f $partialCount)
}

Write-Output 'Hashing the existing Armada library...'
$remote = @(Get-RemoteManifest)
$remoteByPath = @{}
foreach ($item in $remote) { $remoteByPath[[string] $item.rel] = $item }

$usedLocal = @{}
$moves = [Collections.ArrayList]::new()
$reusedBytes = [int64] 0
foreach ($remoteItem in ($remote | Sort-Object rel)) {
    $remoteRel = [string] $remoteItem.rel
    $system = Get-SystemName $remoteRel
    $key = '{0}|{1}|{2}' -f $system, ([int64] $remoteItem.size), ([string] $remoteItem.sha256)
    if (-not $localByContent.ContainsKey($key)) { continue }

    $candidates = @($localByContent[$key] | Where-Object { -not $usedLocal.ContainsKey($_.Rel) })
    if ($candidates.Count -eq 0) { continue }
    $match = @($candidates | Where-Object { $_.Rel -ceq $remoteRel })[0]
    if ($null -eq $match) { $match = $candidates[0] }
    $usedLocal[$match.Rel] = $true
    $reusedBytes += [int64] $match.Size

    if ($match.Rel -cne $remoteRel -and -not $remoteByPath.ContainsKey($match.Rel)) {
        [void] $moves.Add([ordered]@{ from = $remoteRel; to = $match.Rel })
    }
}

$movePayload = [ordered]@{ moves = @($moves) }
$moveJson = ConvertTo-Json -InputObject $movePayload -Compress -Depth 5
$move64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($moveJson))
$moveCode = @'
import base64
import json
import sys
from pathlib import Path

root = (Path.home() / "ROMs").resolve()
payload = json.loads(base64.b64decode(sys.argv[1]))
for move in payload["moves"]:
    source = (root / move["from"]).resolve()
    target = (root / move["to"]).resolve()
    source.relative_to(root)
    target.relative_to(root)
    if not source.is_file() or target.exists():
        raise RuntimeError("unsafe or conflicting rename")
    target.parent.mkdir(parents=True, exist_ok=True)
    source.rename(target)
print(len(payload["moves"]))
'@
if ($moves.Count -gt 0) {
    $renamedCount = [int] (Invoke-RemotePython -Code $moveCode -Argument $move64)
    if ($renamedCount -ne $moves.Count) { throw 'Not all content-matched files were renamed.' }
}

$currentPaths = @{}
foreach ($item in $remote) { $currentPaths[[string] $item.rel] = $item }
foreach ($move in $moves) {
    $from = [string] $move['from']
    $to = [string] $move['to']
    $entry = $currentPaths[$from]
    if ($null -eq $entry) {
        throw 'A content-matched source path disappeared from the in-memory manifest.'
    }
    $currentPaths.Remove($from)
    $currentPaths[$to] = [pscustomobject]@{
        rel = $to
        size = [int64] $entry.size
        sha256 = [string] $entry.sha256
    }
}

# Old temporary descriptors can become invalid after their data file is renamed.
# Move only our own rp6-*-trial leftovers, and keep them recoverable.
$trialExtras = @($currentPaths.Keys | Where-Object {
    -not $localPaths.ContainsKey($_) -and
    [IO.Path]::GetFileName($_) -match '^rp6-.*-trial'
})
if ($trialExtras.Count -gt 0) {
    $cleanupJson = ConvertTo-Json -InputObject @($trialExtras) -Compress
    $cleanup64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($cleanupJson))
    $cleanupCode = @'
import base64
import json
import sys
from datetime import datetime
from pathlib import Path

root = (Path.home() / "ROMs").resolve()
backup = Path.home() / "retroid-pocket-backups" / ("rom-sync-trial-leftovers-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
paths = json.loads(base64.b64decode(sys.argv[1]))
for relative in paths:
    source = (root / relative).resolve()
    source.relative_to(root)
    if not source.is_file():
        raise RuntimeError("trial leftover disappeared")
    target = backup / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    source.rename(target)
print(len(paths))
'@
    $backedUpCount = [int] (Invoke-RemotePython -Code $cleanupCode -Argument $cleanup64)
    if ($backedUpCount -ne $trialExtras.Count) { throw 'Trial-leftover backup was incomplete.' }
    foreach ($relative in $trialExtras) { $currentPaths.Remove($relative) }
    Write-Output ("Moved {0} obsolete trial descriptor(s) to a recoverable Armada backup." -f $trialExtras.Count)
}

$conflicts = [Collections.ArrayList]::new()
$missing = [Collections.ArrayList]::new()
foreach ($item in $local) {
    if (-not $currentPaths.ContainsKey($item.Rel)) {
        [void] $missing.Add($item)
        continue
    }
    $existing = $currentPaths[$item.Rel]
    if ([int64] $existing.size -ne $item.Size -or [string] $existing.sha256 -ne $item.Sha256) {
        [void] $conflicts.Add($item.Rel)
    }
}
if ($conflicts.Count -gt 0 -and -not $RecoverInterruptedTransfer) {
    throw ("Refusing to overwrite {0} destination path conflict(s). Re-run with -RecoverInterruptedTransfer only when resuming this interrupted copy." -f $conflicts.Count)
}
if ($conflicts.Count -gt 0) {
    $recoveryJson = ConvertTo-Json -InputObject @($conflicts) -Compress
    $recovery64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($recoveryJson))
    $recoveryCode = @'
import base64
import json
import sys
from datetime import datetime
from pathlib import Path

root = (Path.home() / "ROMs").resolve()
backup = Path.home() / "retroid-pocket-backups" / ("rom-sync-interrupted-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
paths = json.loads(base64.b64decode(sys.argv[1]))
for relative in paths:
    source = (root / relative).resolve()
    source.relative_to(root)
    if not source.is_file():
        raise RuntimeError("interrupted destination disappeared")
    target = backup / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    source.rename(target)
print(len(paths))
'@
    $recoveredCount = [int] (Invoke-RemotePython -Code $recoveryCode -Argument $recovery64)
    if ($recoveredCount -ne $conflicts.Count) { throw 'Interrupted-file recovery was incomplete.' }
    foreach ($relative in $conflicts) {
        $currentPaths.Remove([string] $relative)
        [void] $missing.Add($localPaths[[string] $relative])
    }
    Write-Output ("Moved {0} interrupted destination file(s) to a recoverable Armada backup." -f $conflicts.Count)
}

$missingBytes = [int64] (($missing | Measure-Object Size -Sum).Sum)
Write-Output ("Reusing {0:N2} GiB already on Armada; transferring {1} files ({2:N2} GiB) over USB." -f ($reusedBytes / 1GB), $missing.Count, ($missingBytes / 1GB))

if ($missing.Count -gt 0) {
    $directories = @($missing | ForEach-Object {
        $slash = $_.Rel.LastIndexOf('/')
        if ($slash -gt 0) { $_.Rel.Substring(0, $slash) }
    } | Where-Object { $_ } | Sort-Object { ($_ -split '/').Count }, { $_ } -Unique)

    $directoryJson = ConvertTo-Json -InputObject @($directories) -Compress
    $directory64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($directoryJson))
    $directoryCode = @'
import base64
import json
import sys
from pathlib import Path

root = (Path.home() / "ROMs").resolve()
directories = json.loads(base64.b64decode(sys.argv[1]))
for relative in directories:
    target = (root / relative).resolve()
    target.relative_to(root)
    target.mkdir(parents=True, exist_ok=True)
print(len(directories))
'@
    [void] (Invoke-RemotePython -Code $directoryCode -Argument $directory64)

    # Smaller sessions make a transient USB re-enumeration cheap to resume.
    $maxBatchBytes = [int64] (2GB)
    $batches = [Collections.ArrayList]::new()
    $currentBatch = [Collections.ArrayList]::new()
    $currentBatchBytes = [int64] 0
    foreach ($item in $missing) {
        if ($currentBatch.Count -gt 0 -and ($currentBatchBytes + $item.Size) -gt $maxBatchBytes) {
            [void] $batches.Add($currentBatch.ToArray())
            $currentBatch = [Collections.ArrayList]::new()
            $currentBatchBytes = 0
        }
        [void] $currentBatch.Add($item)
        $currentBatchBytes += $item.Size
    }
    if ($currentBatch.Count -gt 0) { [void] $batches.Add($currentBatch.ToArray()) }

    $completedBatchBytes = [int64] 0
    for ($batchIndex = 0; $batchIndex -lt $batches.Count; $batchIndex++) {
        $batchItems = @($batches[$batchIndex])
        $batch = [Collections.Generic.List[string]]::new()
        foreach ($item in $batchItems) {
            $remotePath = $RemoteRoot.TrimEnd('/') + '/' + $item.Rel
            $temporaryPath = $remotePath + '.rp6-usb-part'
            $batch.Add('put -p ' + (ConvertTo-SftpQuotedPath $item.FullName) + ' ' + (ConvertTo-SftpQuotedPath $temporaryPath))
            $batch.Add('rename ' + (ConvertTo-SftpQuotedPath $temporaryPath) + ' ' + (ConvertTo-SftpQuotedPath $remotePath))
        }

        # Keep diagnostics in memory so ROM names never enter routine logs.
        $savedErrorAction = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        $sftpExitCode = 1
        for ($attempt = 1; $attempt -le 5; $attempt++) {
            $sftpOutput = @($batch | & sftp.exe -q -b - `
                -o "HostName=$UsbHost" -o 'ConnectTimeout=10' `
                -o 'ServerAliveInterval=15' -o 'ServerAliveCountMax=6' `
                $SshTarget 2>&1)
            $sftpExitCode = $LASTEXITCODE
            if ($sftpExitCode -eq 0) { break }
            if ($attempt -lt 5) {
                Write-Output ("SFTP batch {0}/{1} connection attempt {2}/5 failed; retrying the same atomic batch." -f ($batchIndex + 1), $batches.Count, $attempt)
                Start-Sleep -Seconds 5
            }
        }
        $ErrorActionPreference = $savedErrorAction
        if ($sftpExitCode -ne 0) {
            throw ("SFTP batch {0}/{1} failed before verification. Completed atomic files remain valid; re-run to resume. Exit code: {2}" -f ($batchIndex + 1), $batches.Count, $sftpExitCode)
        }
        $completedBatchBytes += [int64] (($batchItems | Measure-Object Size -Sum).Sum)
        Write-Output ("USB batch {0}/{1} complete; {2:N2} GiB committed this run." -f ($batchIndex + 1), $batches.Count, ($completedBatchBytes / 1GB))
    }
}

Write-Output 'Transfer complete; hashing the full Armada library for verification...'
$verifiedRemote = @(Get-RemoteManifest)
$verifiedByPath = @{}
foreach ($item in $verifiedRemote) { $verifiedByPath[[string] $item.rel] = $item }

$missingAfter = 0
$mismatchAfter = 0
foreach ($item in $local) {
    if (-not $verifiedByPath.ContainsKey($item.Rel)) {
        $missingAfter++
    } else {
        $actual = $verifiedByPath[$item.Rel]
        if ([int64] $actual.size -ne $item.Size -or [string] $actual.sha256 -ne $item.Sha256) {
            $mismatchAfter++
        }
    }
}
$extraAfter = @($verifiedByPath.Keys | Where-Object { -not $localPaths.ContainsKey($_) }).Count
if ($missingAfter -ne 0 -or $mismatchAfter -ne 0) {
    throw ("Verification failed: missing={0}, hash_mismatch={1}." -f $missingAfter, $mismatchAfter)
}

$viceCity = @($local | Where-Object {
    $_.System -eq 'ps2' -and [IO.Path]::GetFileName($_.Rel) -match 'vice.*city'
})
if ($viceCity.Count -ne 1) {
    throw ("Expected exactly one descriptively named Vice City PS2 source; found {0}." -f $viceCity.Count)
}
$trialPs2 = @($verifiedByPath.Keys | Where-Object {
    (Get-SystemName $_) -eq 'ps2' -and [IO.Path]::GetFileName($_) -match 'trial'
})
if ($trialPs2.Count -ne 0) {
    throw 'The PS2 library still contains a trial-named file.'
}

Write-Output ("VERIFIED files={0} bytes={1} extra_destination_files={2}" -f $local.Count, (($local | Measure-Object Size -Sum).Sum), $extraAfter)
Write-Output ("VICE_CITY_FILENAME={0}" -f [IO.Path]::GetFileName($viceCity[0].Rel))
