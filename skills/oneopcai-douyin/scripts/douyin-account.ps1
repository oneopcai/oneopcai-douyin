$ErrorActionPreference = 'Stop'

function Initialize-PrivateDirectory([string] $Path) {
    $directory = New-Item -ItemType Directory -Path $Path -Force
    if (($directory.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw "Authentication directory cannot be a junction or symbolic link: $Path"
    }

    $identity = [Security.Principal.WindowsIdentity]::GetCurrent().User
    $acl = [Security.AccessControl.DirectorySecurity]::new()
    $acl.SetAccessRuleProtection($true, $false)
    $acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new(
        $identity, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow'
    ))
    if ($PSVersionTable.PSEdition -eq 'Core') {
        [IO.FileSystemAclExtensions]::SetAccessControl($directory, $acl)
    } else {
        $directory.SetAccessControl($acl)
    }
}

if ($args.Count -eq 1 -and $args[0] -in @('--help', '-h')) {
    Write-Output 'Usage: .\douyin-account.ps1 <default|account-alias> <douyin-open-cli arguments>'
    return
}
if ($args.Count -lt 2) {
    throw 'Specify an account alias and a CLI command. Use --help for usage.'
}

$account = [string] $args[0]
if ($account -cnotmatch '\A[a-z0-9][a-z0-9-]{0,31}\z' -or
    $account -match '\A(?:con|prn|aux|nul|com[0-9]|lpt[0-9])\z') {
    throw 'Use a lowercase alias of 1 to 32 letters, digits or hyphens, starting with a letter or digit. Windows device names are reserved.'
}
$cliArguments = $args[1..($args.Count - 1)]

$localAppData = [Environment]::GetFolderPath('LocalApplicationData')
if (-not $localAppData) {
    throw 'Windows LocalApplicationData is unavailable.'
}
$cli = Join-Path $localAppData 'douyin-open-cli\bin\douyin-open-cli.exe'
if (-not (Test-Path -LiteralPath $cli -PathType Leaf)) {
    $installedCli = Get-Command douyin-open-cli.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $installedCli) {
        throw 'Install the official douyin-open-cli executable or add it to PATH.'
    }
    $cli = $installedCli.Source
}

$authDirectory = $null
if ($account -ne 'default') {
    $profilesDirectory = Join-Path $localAppData 'DouyinOpenCliProfiles'
    Initialize-PrivateDirectory $profilesDirectory
    $authDirectory = Join-Path $profilesDirectory $account
    Initialize-PrivateDirectory $authDirectory
}

$previousAuthDirectory = $env:DOUYIN_OPEN_CLI_AUTH_DIR
try {
    $env:DOUYIN_OPEN_CLI_AUTH_DIR = $authDirectory
    & $cli @cliArguments
    $cliExitCode = $LASTEXITCODE
} finally {
    $env:DOUYIN_OPEN_CLI_AUTH_DIR = $previousAuthDirectory
}
exit $cliExitCode
