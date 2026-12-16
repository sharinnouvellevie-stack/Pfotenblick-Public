param(
    [Parameter(Mandatory=$true)][string]$InstallDir,
    [Parameter(Mandatory=$true)][string]$SetupPath,
    [switch]$SetupIconOnly
)
$ErrorActionPreference = 'Stop'
$manifest = Get-Content -Raw -LiteralPath (Join-Path $InstallDir 'pfotenblick-package.json') | ConvertFrom-Json
$viewerPath = Join-Path $InstallDir $manifest.viewer
$iconPath = Join-Path $InstallDir $manifest.app_icon.file_name
$shell = New-Object -ComObject WScript.Shell
if ($manifest.package -ge 17) { . (Join-Path $InstallDir 'Pfotenblick-Verknuepfungen.ps1') -InstallDir $InstallDir }
$linkPaths = @((Join-Path $InstallDir 'Pfotenblick.lnk'), (Join-Path $InstallDir 'FirestormOS-Pfotenblick.lnk'))
foreach ($folderName in @('DesktopDirectory','CommonDesktopDirectory')) {
    $folderPath = [Environment]::GetFolderPath($folderName)
    if ($folderPath) {
        foreach ($linkName in @('Pfotenblick.lnk','FirestormOS-Pfotenblick.lnk')) { $linkPaths += Join-Path $folderPath $linkName }
    }
}
$startMenuLinks = @()
foreach ($folderName in @('Programs','CommonPrograms')) {
    $folderPath = [Environment]::GetFolderPath($folderName)
    if ($folderPath) { $startMenuLinks += Join-Path $folderPath 'FirestormOS-Pfotenblick/FirestormOS-Pfotenblick.lnk' }
}
$linkPaths += $startMenuLinks
if ($manifest.package -ge 21) {
    $linkPaths = Get-PfotenblickShortcutPaths $InstallDir
    foreach ($folderName in @('Programs','CommonPrograms')) {
        $folderPath = [Environment]::GetFolderPath($folderName)
        if ($folderPath) {
            foreach ($group in @('FirestormOS-Pfotenblick','Pfotenblick')) {
                $startMenuLinks += Join-Path $folderPath ($group + '/Pfotenblick.lnk')
            }
        }
    }
}
$checkedLinks = 0
$checkedStartMenu = 0
foreach ($linkPath in ($linkPaths | Select-Object -Unique)) {
    if (!(Test-Path -LiteralPath $linkPath)) { continue }
    $link = $shell.CreateShortcut($linkPath)
    if ($link.TargetPath -ne $viewerPath) { continue }
    if ($manifest.package -ge 17) {
        $canonical = Test-PfotenblickSamePath $linkPath (Join-Path $InstallDir 'Pfotenblick.lnk')
        if (!(Test-PfotenblickIconLocation $link.IconLocation $iconPath)) {
            if ($canonical) { throw 'Wrong cat icon on the installed Pfotenblick launcher' }
            Write-Warning "Older viewer shortcut has a different icon: $linkPath"
            continue
        }
        if ($canonical -and ($link.Arguments -cne $manifest.launch_arguments -or $link.WorkingDirectory -ne $InstallDir)) {
            throw 'The installed Pfotenblick launcher has incorrect startup options'
        }
    } else {
        if ($link.IconLocation -notmatch '^(.*),0$' -or $Matches[1].Trim('"') -ne $iconPath) { throw "Wrong cat icon on $linkPath" }
        if (!$link.Arguments.Contains($manifest.launch_arguments)) { throw "Startup options changed on $linkPath" }
        if ($link.WorkingDirectory -ne $InstallDir) { throw "Wrong working directory on $linkPath" }
    }
    $checkedLinks++
    if ($startMenuLinks -contains $linkPath) { $checkedStartMenu++ }
}
$minimumLinks = if ($manifest.package -ge 21) { 3 } else { 5 }
if (!$SetupIconOnly -and ($checkedLinks -lt $minimumLinks -or $checkedStartMenu -lt 1)) { throw "Expected $minimumLinks installed viewer links including the start menu; found $checkedLinks/$checkedStartMenu" }

# Read actual Windows executable icons after the delivered installer ran.
# This catches an MUI override or an accidental fallback to Firestorm artwork.
Add-Type -AssemblyName System.Drawing
function Get-RenderedIcon([System.Drawing.Icon]$Icon) {
    # ToBitmap can discard an executable icon's AND transparency mask. Render
    # both HICONs through GDI+ onto the same opaque background, as Windows does.
    $rendered = New-Object System.Drawing.Bitmap(32,32)
    $graphics = [System.Drawing.Graphics]::FromImage($rendered)
    try {
        $graphics.Clear([System.Drawing.Color]::FromArgb(255,37,42,51))
        $graphics.DrawIcon($Icon, (New-Object System.Drawing.Rectangle(0,0,32,32)))
    } finally { $graphics.Dispose() }
    return $rendered
}
# Decode the PNG-backed ICO through Windows for both sides. The .NET Icon
# file constructor corrupts the small PNG frames in this multisize ICO.
$referenceIcon = [System.Drawing.Icon]::ExtractAssociatedIcon($iconPath)
if (!$referenceIcon) { throw 'Windows cannot read the installed reference cat icon' }
$reference = Get-RenderedIcon $referenceIcon
$executablePaths = @($SetupPath)
if (!$SetupIconOnly) { $executablePaths += Join-Path $InstallDir 'uninst.exe' }
try {
    foreach ($executablePath in $executablePaths) {
        $extractedIcon = [System.Drawing.Icon]::ExtractAssociatedIcon($executablePath)
        if (!$extractedIcon) { throw "Windows cannot read the icon: $executablePath" }
        $bitmap = Get-RenderedIcon $extractedIcon
        try {
            if ($bitmap.Width -ne $reference.Width -or $bitmap.Height -ne $reference.Height) { throw "Wrong icon size on $executablePath" }
            for ($y = 0; $y -lt $reference.Height; $y++) {
                for ($x = 0; $x -lt $reference.Width; $x++) {
                    $expected = $reference.GetPixel($x,$y)
                    $actual = $bitmap.GetPixel($x,$y)
                    if ($actual.A -ne $expected.A -or ($expected.A -gt 0 -and
                        ([Math]::Abs([int]$actual.R - [int]$expected.R) -gt 2 -or
                         [Math]::Abs([int]$actual.G - [int]$expected.G) -gt 2 -or
                         [Math]::Abs([int]$actual.B - [int]$expected.B) -gt 2))) {
                        $reference.Save((Join-Path $InstallDir 'Pfotenblick-Icon-Expected.png'))
                        $bitmap.Save((Join-Path $InstallDir 'Pfotenblick-Icon-Actual.png'))
                        throw "Executable does not display the cat icon: $executablePath (pixel $x,$y expected $expected actual $actual)"
                    }
                }
            }
        } finally { $bitmap.Dispose(); $extractedIcon.Dispose() }
    }
} finally { $reference.Dispose(); $referenceIcon.Dispose() }
if ($SetupIconOnly) { Write-Output 'Windows installer cat icon verified before full compression.' }
else { Write-Output "Windows cat icons verified: $checkedLinks launcher shortcuts, installer and uninstaller." }
