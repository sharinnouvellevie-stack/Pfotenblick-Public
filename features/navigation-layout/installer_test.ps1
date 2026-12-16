param([Parameter(Mandatory=$true)][string]$FixtureDir)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$verifierText = [System.IO.File]::ReadAllText((Join-Path $repo 'native/titlebar-cat/verify_complete.ps1'))
$entryTestPath = Join-Path $FixtureDir 'pfotenblick-entry-test.json'
$entryTest = Test-Path -LiteralPath $entryTestPath
$startMarker = if ($entryTest) { '    if ($manifest.package -ge 13) {' } else { '    if ($manifest.package -ge 12) {' }
$start = $verifierText.IndexOf($startMarker)
$end = $verifierText.IndexOf('    [xml]$textures', $start)
if ($start -lt 0 -or $end -le $start) { throw 'Exact navigation installation check missing' }
$navigationCheck = [scriptblock]::Create($verifierText.Substring($start, $end - $start))
$InstallDir = (Resolve-Path $FixtureDir).Path
$viewer = Join-Path $InstallDir 'entry-test-viewer.bin'
$manifest = [pscustomobject]@{
    package = 12
    navigation_layout = [pscustomobject]@{
        button_panel_width = 296
        native_controls_retained = $true
        hidden_buttons = @('About_Land','PersonalLighting')
    }
}
if ($entryTest) { $manifest = Get-Content -Raw -LiteralPath $entryTestPath | ConvertFrom-Json }
# Reproduce the typed variable left by the earlier writing-preferences check.
# Dot-sourcing runs the actual verifier section in exactly the same scope.
[xml]$panel = '<panel name="writing-preferences-sentinel" />'
. $navigationCheck
if ($panel.DocumentElement.GetAttribute('name') -ne 'writing-preferences-sentinel') {
    throw 'Navigation check overwrote the earlier typed writing-preferences variable'
}
$englishPath = Join-Path $InstallDir 'skins/default/xui/en/panel_navigation_bar.xml'
$originalBytes = [System.IO.File]::ReadAllBytes($englishPath)
try {
    [xml]$invalidNavigation = [System.IO.File]::ReadAllText($englishPath)
    $invalidNavigation.SelectSingleNode("//button[@name='About_Land']").SetAttribute('visible','true')
    $invalidNavigation.Save($englishPath)
    $rejected = $false
    try { . $navigationCheck } catch {
        if ($_.Exception.Message -notlike '*Unwanted navigation button still shown*') { throw }
        $rejected = $true
    }
    if (!$rejected) { throw 'Installer accepted an unwanted visible navigation button' }
} finally {
    [System.IO.File]::WriteAllBytes($englishPath, $originalBytes)
}
if ($entryTest) {
    $entryTestInventory = Join-Path $InstallDir 'skins/default/xui/en/panel_main_inventory.xml'
    $entryTestInventoryBytes = [System.IO.File]::ReadAllBytes($entryTestInventory)
    try {
        [xml]$missingEntryTestDoc = [System.IO.File]::ReadAllText($entryTestInventory)
        $missingEntryTestTab = $missingEntryTestDoc.SelectSingleNode("//panel[@name='pfotenblick_wardrobe_tab']")
        $null = $missingEntryTestTab.ParentNode.RemoveChild($missingEntryTestTab)
        $missingEntryTestDoc.Save($entryTestInventory)
        $entryTestRejected = $false
        try { . $navigationCheck } catch {
            if ($_.Exception.Message -notlike '*Wardrobe inventory tab missing or misplaced*') { throw }
            $entryTestRejected = $true
        }
        if (!$entryTestRejected) { throw 'Installer accepted a missing wardrobe tab' }
    } finally {
        [System.IO.File]::WriteAllBytes($entryTestInventory, $entryTestInventoryBytes)
    }
}
Write-Output 'Actual navigation installer check passed with the earlier typed XML variable in scope; visible unwanted button correctly rejected.'
