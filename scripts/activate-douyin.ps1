# Dot-source in the PowerShell session that runs Douyin commands.
$douyinLauncher = Join-Path $PSScriptRoot 'douyin-account.py'
$douyinPython = Get-Command python.exe, py.exe, python3.exe -CommandType Application -ErrorAction SilentlyContinue |
    Select-Object -First 1
if (-not $douyinPython) {
    throw 'Install Python 3.8 or newer before loading the Douyin extension.'
}
$douyinPythonPath = $douyinPython.Source
$douyinPythonArgs = @()
if ($douyinPython.Name -eq 'py.exe') {
    $douyinPythonArgs = @('-3')
}
$douyinShellFunction = {
    # Encode argv so Windows PowerShell preserves embedded quotes and empty arguments.
    $json = ConvertTo-Json -InputObject @($args | ForEach-Object { [string] $_ }) -Compress
    $encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($json))
    & $douyinPythonPath @douyinPythonArgs $douyinLauncher --shell-argv64 $encoded
}.GetNewClosure()
Set-Item -Path 'Function:douyin-open-cli' -Value $douyinShellFunction
Remove-Variable douyinLauncher, douyinPython, douyinPythonPath, douyinPythonArgs, douyinShellFunction
