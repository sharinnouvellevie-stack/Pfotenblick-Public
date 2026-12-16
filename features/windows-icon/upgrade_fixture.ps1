param([Parameter(Mandatory=$true)][string]$InstallDir, [ValidateSet('Seed','Check')][string]$Mode)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'repair_shortcuts.ps1') -InstallDir $InstallDir
$viewer = Join-Path $InstallDir 'FirestormOS-Pfotenblick.exe'
$shell = New-Object -ComObject WScript.Shell
# Seed the exact eight locations used by packages 14-20, not the new names.
$paths = @((Join-Path $InstallDir 'Pfotenblick.lnk'), (Join-Path $InstallDir 'FirestormOS-Pfotenblick.lnk'))
foreach ($scope in @('DesktopDirectory','CommonDesktopDirectory')) {
    $folder = [Environment]::GetFolderPath($scope)
    if ($folder) {
        foreach ($name in @('Pfotenblick.lnk','FirestormOS-Pfotenblick.lnk')) { $paths += Join-Path $folder $name }
    }
}
foreach ($scope in @('Programs','CommonPrograms')) {
    $folder = [Environment]::GetFolderPath($scope)
    if ($folder) { $paths += Join-Path $folder 'FirestormOS-Pfotenblick/FirestormOS-Pfotenblick.lnk' }
}
if ($Mode -eq 'Seed') {
    foreach ($path in $paths) {
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $path) | Out-Null
        $link = $shell.CreateShortcut($path)
        $link.TargetPath = $viewer
        $link.Arguments = '--settings settings_pfotenblick.xml --custom-upgrade-fixture'
        $link.WorkingDirectory = $InstallDir
        $link.IconLocation = (Join-Path $env:SystemRoot 'System32/shell32.dll') + ',0'
        $link.Save()
    }
    Write-Output "Seeded $($paths.Count) older viewer links in install, user/common desktop and user/common start menu locations."
} else {
    $manifest = Get-Content -Raw -LiteralPath (Join-Path $InstallDir 'pfotenblick-package.json') | ConvertFrom-Json
    $icon = Join-Path $InstallDir $manifest.app_icon.file_name
    $checked = 0
    foreach ($path in $paths) {
        if ($manifest.package -ge 21 -and [IO.Path]::GetFileName($path) -ieq 'FirestormOS-Pfotenblick.lnk') {
            if (Test-Path -LiteralPath $path) { throw "A long legacy label survived installation: $path" }
            $matching = @(Get-ChildItem -LiteralPath (Split-Path -Parent $path) -Filter 'Pfotenblick*.lnk' -File | Where-Object {
                $candidate = $shell.CreateShortcut($_.FullName)
                (Test-PfotenblickSamePath $candidate.TargetPath $viewer) -and
                (Test-PfotenblickIconLocation $candidate.IconLocation $icon) -and
                $candidate.Arguments -ceq '--settings settings_pfotenblick.xml --custom-upgrade-fixture'
            })
            if (!$matching.Count) { throw "No renamed launcher retained the previous custom options: $path" }
            $checked++
            continue
        }
        if (!(Test-Path -LiteralPath $path -PathType Leaf)) { throw "Seeded upgrade link disappeared: $path" }
        $link = $shell.CreateShortcut($path)
        if (!(Test-PfotenblickSamePath $link.TargetPath $viewer) -or !(Test-PfotenblickIconLocation $link.IconLocation $icon)) {
            throw "Installer failed to upgrade an older viewer link: $path"
        }
        $checked++
    }
    Write-Output "Installed upgrade passed: all $checked pre-existing launch locations use the personal cat; legacy names shortened and custom options retained."
}
