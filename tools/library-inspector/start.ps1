[CmdletBinding()]
param(
    [string] $SshTarget = 'pocket6-linux',
    [int] $Port = 8765,
    [switch] $UseCachedSnapshot
)

$ErrorActionPreference = 'Stop'
$scriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$arguments = @(
    (Join-Path $scriptRoot 'server.py'),
    '--ssh-target', $SshTarget,
    '--port', $Port
)
if ($UseCachedSnapshot) {
    $arguments += '--no-refresh'
}
& python @arguments
