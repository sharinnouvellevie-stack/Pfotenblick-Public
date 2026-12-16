param([Parameter(Mandatory=$true)][string]$InstallDir)
$ErrorActionPreference='Stop'
$InstallDir=(Resolve-Path -LiteralPath $InstallDir).Path
$plugins=Join-Path ${env:ProgramFiles(x86)} 'NSIS/Plugins'
$plugin=Get-ChildItem -LiteralPath $plugins -Recurse -Filter System.dll | Select-Object -First 1
if (!$plugin) { throw 'NSIS System.dll test fixture missing' }
$directory=Join-Path $env:TEMP ('Pfotenblick NSIS context '+[guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($directory)
$original=[Environment]::CurrentDirectory
Copy-Item -LiteralPath $plugin.FullName -Destination (Join-Path $directory 'System.dll')
Push-Location -LiteralPath $directory
try {
    [Environment]::CurrentDirectory=$directory
    # Windows can normalize a TEMP path containing an 8.3 user-directory name.
    # Compare observed caller state with observed state after the helper.
    $expectedCurrentDirectory=[Environment]::CurrentDirectory
    $expectedLocation=(Get-Location).Path
    & (Join-Path $InstallDir 'Pfotenblick-Kater-Pruefung.ps1') -InstallDir $InstallDir
    if ([Environment]::CurrentDirectory -ne $expectedCurrentDirectory -or (Get-Location).Path -ne $expectedLocation) {
        throw "Personal cat verification did not restore caller state: expected CLR '$expectedCurrentDirectory', actual '$([Environment]::CurrentDirectory)'; expected PS '$expectedLocation', actual '$((Get-Location).Path)'"
    }
    Write-Output 'Personal cat installer context passed with an actual native NSIS System.dll in the working directory.'
} finally {
    Pop-Location
    [Environment]::CurrentDirectory=$original
    Remove-Item -LiteralPath $directory -Recurse -Force
}
