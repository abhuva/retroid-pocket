[CmdletBinding()]
param(
    [string] $SshTarget = 'pocket6-linux',
    [int] $Port = 8765,
    [string] $CanonicalRoot = 'D:\ROMS',
    [switch] $RefreshOnStart,
    [switch] $UseCachedSnapshot,
    [switch] $EnableLibraryChanges
)

$ErrorActionPreference = 'Stop'
$scriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$arguments = @(
    (Join-Path $scriptRoot 'server.py'),
    '--ssh-target', $SshTarget,
    '--port', $Port,
    '--canonical-root', $CanonicalRoot
)
if ($RefreshOnStart -and -not $UseCachedSnapshot) {
    $arguments += '--refresh'
}
if ($EnableLibraryChanges) {
    $arguments += '--enable-library-changes'
}
& python @arguments
