param([string]$FixtureRoot = (Join-Path $env:RUNNER_TEMP 'Pfotenblick shortcut tests'))
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'repair_shortcuts.ps1')
function Require([bool]$Condition, [string]$Message) { if (!$Condition) { throw $Message } }
$testRoot = Join-Path $FixtureRoot ([guid]::NewGuid().ToString())
$directory = Join-Path $testRoot ('Pfotenblick Pr' + [char]0x00fc + 'fung, with spaces')
New-Item -ItemType Directory -Force -Path $directory | Out-Null
$viewer = Join-Path $directory 'FirestormOS-Pfotenblick.exe'
$icon = Join-Path $directory 'Pfotenblick-Katze-0123456789ab.ico'
[IO.File]::WriteAllText($viewer, 'fixture; never executed')
[IO.File]::WriteAllText($icon, 'fixture; string persistence only')
$manifest = @{ package=17; viewer='FirestormOS-Pfotenblick.exe'; launch_arguments='--settings settings_pfotenblick.xml';
               app_icon=@{file_name='Pfotenblick-Katze-0123456789ab.ico'} }
$manifest | ConvertTo-Json -Depth 5 | Set-Content -Encoding UTF8 (Join-Path $directory 'pfotenblick-package.json')
$shell = New-Object -ComObject WScript.Shell
function New-TestLink([string]$Path, [string]$Target, [string]$Arguments, [string]$Icon) {
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Path) | Out-Null
    $link = $shell.CreateShortcut($Path)
    $link.TargetPath = $Target; $link.Arguments = $Arguments
    $link.WorkingDirectory = $directory; $link.Description = 'Preserve this description'
    $link.IconLocation = $Icon
    $link.Save()
}
try {
    $main = Join-Path $directory 'Pfotenblick.lnk'
    New-TestLink $main $viewer $manifest.launch_arguments ($viewer + ',0')
    $paths = @()
    foreach ($scope in @('user-desktop','common-desktop','user-programs','common-programs')) {
        $path = Join-Path $testRoot ($scope + '/FirestormOS-Pfotenblick.lnk')
        New-TestLink $path $viewer '--grid custom-grid --custom-option' ($viewer + ',0')
        $paths += $path
    }
    $other = Join-Path $testRoot 'other-viewer/Pfotenblick.lnk'
    New-TestLink $other (Join-Path $testRoot 'other-viewer/viewer.exe') '--other-profile' ($viewer + ',0')
    $otherBefore = [IO.File]::ReadAllBytes($other)
    $result = Repair-PfotenblickShortcutIcons -Directory $directory -CandidatePaths ($paths + $other)
    Require ($result.Repaired -eq 5 -and $result.OtherInstallations -eq 1) 'Old icons from both user and common folders were not repaired'
    foreach ($path in $paths) {
        $link = $shell.CreateShortcut($path)
        Require (Test-PfotenblickIconLocation $link.IconLocation $icon) 'An old viewer icon survived repair'
        Require ($link.Arguments -ceq '--grid custom-grid --custom-option') 'Custom launch options changed'
        Require ($link.Description -ceq 'Preserve this description') 'Description changed'
    }
    Require ([Convert]::ToBase64String([IO.File]::ReadAllBytes($other)) -ceq [Convert]::ToBase64String($otherBefore)) 'Another installation shortcut was rewritten'
    $repeat = Repair-PfotenblickShortcutIcons -Directory $directory -CandidatePaths $paths
    Require ($repeat.Repaired -eq 0 -and $repeat.AlreadyCorrect -eq 5) 'Repeating repair modified already correct shortcuts'
    Require (Test-PfotenblickIconLocation ('"' + $icon + '", 0') $icon) 'Quoted icon path or whitespace index was rejected'
    Require (!(Test-PfotenblickIconLocation ($icon + ',1') $icon)) 'Wrong icon index was accepted'
    $locked = Join-Path $testRoot 'read-only/Pfotenblick.lnk'
    New-TestLink $locked $viewer '--preserve-options' ($viewer + ',0')
    (Get-Item -LiteralPath $locked).IsReadOnly = $true
    $limited = Repair-PfotenblickShortcutIcons -Directory $directory -CandidatePaths @($locked) -WarningAction SilentlyContinue
    Require ($limited.Warnings -eq 1) 'A read-only older link was not reported as a warning'
    Require (Test-PfotenblickIconLocation ($shell.CreateShortcut($main)).IconLocation $icon) 'A protected older link damaged the valid main launcher'
    (Get-Item -LiteralPath $locked).IsReadOnly = $false
    # Package 21: migrate only the former standard label, including links
    # whose icon was already repaired. Preserve distinct options on collision.
    $manifest.package = 21
    $manifest | ConvertTo-Json -Depth 5 | Set-Content -Encoding UTF8 (Join-Path $directory 'pfotenblick-package.json')
    $names = Repair-PfotenblickShortcutIcons -Directory $directory -CandidatePaths $paths
    Require ($names.Renamed -eq 4) 'Legacy labels were not shortened when icons were already correct'
    $shortPaths = @()
    foreach ($path in $paths) {
        $shortPath = Join-Path (Split-Path -Parent $path) 'Pfotenblick.lnk'
        Require (!(Test-Path -LiteralPath $path) -and (Test-Path -LiteralPath $shortPath)) 'The long legacy label survived'
        $renamedLink = $shell.CreateShortcut($shortPath)
        Require ($renamedLink.Arguments -ceq '--grid custom-grid --custom-option') 'Renaming lost custom options'
        Require ($renamedLink.Description -ceq 'Preserve this description') 'Renaming lost the description'
        $shortPaths += $shortPath
    }
    $again = Repair-PfotenblickShortcutIcons -Directory $directory -CandidatePaths $shortPaths
    Require ($again.Renamed -eq 0 -and $again.Repaired -eq 0) 'Short labels were not idempotent'
    $collision = Join-Path $testRoot 'collision/Pfotenblick.lnk'
    $legacy = Join-Path $testRoot 'collision/FirestormOS-Pfotenblick.lnk'
    New-TestLink $collision (Join-Path $testRoot 'another-viewer.exe') '--other-installation' ($viewer + ',0')
    $collisionBefore = [Convert]::ToBase64String([IO.File]::ReadAllBytes($collision))
    New-TestLink $legacy $viewer '--custom-collision' ($icon + ',0')
    $conflict = Repair-PfotenblickShortcutIcons -Directory $directory -CandidatePaths @($legacy)
    $kept = Join-Path (Split-Path -Parent $legacy) 'Pfotenblick (bisheriger Start).lnk'
    Require ($conflict.Renamed -eq 1 -and ($shell.CreateShortcut($kept)).Arguments -ceq '--custom-collision') 'A name collision lost an existing launch profile'
    Require ([Convert]::ToBase64String([IO.File]::ReadAllBytes($collision)) -ceq $collisionBefore) 'A name collision overwrote another installation'
    $duplicate = Join-Path (Split-Path -Parent $shortPaths[0]) 'FirestormOS-Pfotenblick.lnk'
    Copy-Item -LiteralPath $shortPaths[0] -Destination $duplicate
    $deduplicated = Repair-PfotenblickShortcutIcons -Directory $directory -CandidatePaths @($duplicate)
    Require ($deduplicated.DuplicatesRemoved -eq 1 -and !(Test-Path -LiteralPath $duplicate)) 'An identical old launcher was not consolidated'
    $different = Join-Path (Split-Path -Parent $shortPaths[1]) 'FirestormOS-Pfotenblick.lnk'
    New-TestLink $different $viewer '--different-profile' ($icon + ',0')
    $distinct = Repair-PfotenblickShortcutIcons -Directory $directory -CandidatePaths @($different)
    Require ($distinct.Renamed -eq 1 -and $distinct.DuplicatesRemoved -eq 0) 'Distinct profiles were incorrectly merged'
    $custom = Join-Path $testRoot 'custom/Mein eigener Viewer.lnk'
    New-TestLink $custom $viewer '--my-profile' ($viewer + ',0')
    $customResult = Repair-PfotenblickShortcutIcons -Directory $directory -CandidatePaths @($custom)
    Require ($customResult.Renamed -eq 0 -and (Test-Path -LiteralPath $custom)) 'A user-chosen label was renamed'
    Remove-Item -LiteralPath $main
    $failed = $false
    try { Repair-PfotenblickShortcutIcons -Directory $directory -CandidatePaths @() | Out-Null } catch { $failed = $true }
    Require $failed 'A missing mandatory main launcher was accepted'
    Write-Output 'Shortcut upgrade checks passed: real WScript links, both scopes, short labels, collision profiles preserved, identical launchers consolidated, custom labels and foreign installs unchanged, repeated repair, Unicode/commas, read-only warning and missing-main failure.'
} finally {
    Get-ChildItem -LiteralPath $testRoot -Recurse -File -ErrorAction SilentlyContinue | ForEach-Object { $_.IsReadOnly = $false }
    Remove-Item -LiteralPath $testRoot -Recurse -Force -ErrorAction SilentlyContinue
}
