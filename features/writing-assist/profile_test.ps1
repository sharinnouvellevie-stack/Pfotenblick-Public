param([Parameter(Mandatory=$true)][string]$InstallDir)
$ErrorActionPreference = 'Stop'
$feature = $PSScriptRoot
$script = Join-Path $feature 'initialize_writing.ps1'
$powershell = Join-Path $env:WINDIR 'SysWOW64/WindowsPowerShell/v1.0/powershell.exe'
$root = Join-Path ([System.IO.Path]::GetTempPath()) ('Pfotenblick writing tests ' + [Guid]::NewGuid().ToString('N'))
[void][System.IO.Directory]::CreateDirectory($root)

function Assert($Condition, [string]$Message) { if (!$Condition) { throw $Message } }
function Write-Utf8([string]$Path, [string]$Value) {
    [void][System.IO.Directory]::CreateDirectory([System.IO.Path]::GetDirectoryName($Path))
    [System.IO.File]::WriteAllText($Path, $Value, (New-Object System.Text.UTF8Encoding($false)))
}
function Read-Xml([string]$Path) { $d = New-Object System.Xml.XmlDocument; $d.Load($Path); return ,$d }
function Value($Map, [string]$Name) { return ,$Map.SelectSingleNode("key[text()='$Name']/following-sibling::*[1]") }
function File-Hash([string]$Path) {
    $s = [System.IO.File]::OpenRead($Path); $h = [System.Security.Cryptography.SHA256]::Create()
    try { return [BitConverter]::ToString($h.ComputeHash($s)) } finally { $s.Dispose(); $h.Dispose() }
}
function Initialize([string]$Folder, [bool]$ExpectedSuccess=$true) {
    $previousPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $output = & $powershell -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $script -InstallDir $InstallDir -UserSettingsDir $Folder 2>&1
        $code = $LASTEXITCODE
    } finally { $ErrorActionPreference = $previousPreference }
    if ($ExpectedSuccess) { Assert ($code -eq 0) ($output -join "`n") }
    else { Assert ($code -ne 0) 'Invalid personal XML was not rejected' }
}

try {
    $existing = Join-Path $root 'existing user settings'
    $oldSettings = Join-Path $existing 'settings.xml'
    Write-Utf8 $oldSettings '<llsd><map><key>RenderFarClip</key><map><key>Type</key><string>F32</string><key>Value</key><real>192</real></map><key>ClientSettingsFile</key><map><key>Type</key><string>String</string><key>Value</key><string>original-settings-must-not-be-overwritten.xml</string></map><key>SpellCheckDictionary</key><map><key>Type</key><string>String</string><key>Value</key><string>English (United States),Second Life Glossary</string></map></map></llsd>'
    $oldHash = File-Hash $oldSettings
    $replace = Join-Path $existing 'autoreplace.xml'
    $greeting = 'Liebe Gr' + [char]0xfc + [char]0xdf + 'e'
    Write-Utf8 $replace ('<llsd><array><map><key>name</key><string>Meine Liste</string><key>replacements</key><map><key>lg</key><string>' + $greeting + '</string><key>kanst</key><string>Meine bewusste Auswahl</string></map></map></array></llsd>')
    $replaceHash = File-Hash $replace
    $catalog = Join-Path $existing 'dictionaries/dictionaries.xml'
    Write-Utf8 $catalog '<llsd><array><map><key>name</key><string>mein_woerterbuch</string><key>language</key><string>Meine Sprache</string><key>is_primary</key><boolean>1</boolean></map></array></llsd>'
    Initialize $existing
    Assert ((File-Hash $oldSettings) -eq $oldHash) 'Original Firestorm settings changed'
    $profilePath = Join-Path $existing 'settings_pfotenblick.xml'
    $writingProfile = Read-Xml $profilePath; $map = $writingProfile.SelectSingleNode('/llsd/map')
    Assert ((Value (Value $map 'RenderFarClip') 'Value').InnerText -eq '192') 'Existing graphics preference lost'
    Assert (!(Value $map 'ClientSettingsFile')) 'Copied profile redirects saving back to original settings'
    foreach ($name in @('AutoReplace','SpellCheck')) {
        Assert ((Value (Value $map $name) 'Value').InnerText -eq '1') "Writing control was not enabled: $name"
    }
    Assert ((Value (Value $map 'SpellCheckDictionary') 'Value').InnerText -eq 'Pfotenblick Deutsch,Second Life Glossary') 'German dictionary not selected'
    $lists = Read-Xml $replace
    Assert ($lists.SelectNodes('/llsd/array/map').Count -eq 2) 'Personal list not retained or bundled list duplicated'
    $personal = $lists.SelectSingleNode('/llsd/array/map[1]')
    Assert ((Value (Value $personal 'replacements') 'lg').InnerText -ceq $greeting) 'Personal umlaut text changed'
    Assert ((Value (Value $personal 'replacements') 'kanst').InnerText -ceq 'Meine bewusste Auswahl') 'Personal correction priority lost'
    Assert ((File-Hash ($replace + '.pfotenblick-vor-schreibhilfe.bak')) -eq $replaceHash) 'Original correction backup differs'
    $dicts = Read-Xml $catalog
    Assert ($dicts.SelectNodes('/llsd/array/map').Count -eq 2) 'Existing dictionary catalog not extended safely'

    # A later install must respect disabled controls and a deleted correction
    # list rather than silently resetting the user's preferences.
    (Value (Value $map 'AutoReplace') 'Value').InnerText = '0'
    (Value (Value $map 'SpellCheck') 'Value').InnerText = '0'
    $writingProfile.Save($profilePath)
    [void]$lists.SelectSingleNode('/llsd/array').RemoveChild($lists.SelectSingleNode('/llsd/array/map[2]'))
    $lists.Save($replace)
    $changedSettings = File-Hash $profilePath; $changedLists = File-Hash $replace
    Initialize $existing
    Assert ((File-Hash $profilePath) -eq $changedSettings) 'Reinstall re-enabled disabled writing controls'
    Assert ((File-Hash $replace) -eq $changedLists) 'Reinstall restored a deliberately removed list'

    # An installed package-4 profile must receive only the new rules, without
    # resetting switches or restoring v1 rules that were deliberately deleted.
    $upgrade = Join-Path $root 'upgrade from package 4'
    [void][System.IO.Directory]::CreateDirectory($upgrade)
    $upgradeProfile = Join-Path $upgrade 'settings_pfotenblick.xml'
    [System.IO.File]::Copy($profilePath, $upgradeProfile)
    $upgradeProfileHash = File-Hash $upgradeProfile
    $oldDefaults = Read-Xml (Join-Path $InstallDir 'app_settings/pfotenblick/autoreplace_baseline_v1.xml')
    $oldList = $oldDefaults.SelectSingleNode('/llsd/array/map')
    $oldMap = Value $oldList 'replacements'
    $removed = $oldMap.SelectSingleNode("key[text()='kanst']")
    [void]$oldMap.RemoveChild($removed.SelectSingleNode('following-sibling::*[1]'))
    [void]$oldMap.RemoveChild($removed)
    (Value $oldMap 'leuft').InnerText = 'Meine vorhandene Korrektur'
    $customKey = $oldDefaults.CreateElement('key'); $customKey.InnerText = 'mapf'
    $customValue = $oldDefaults.CreateElement('string'); $customValue.InnerText = 'Mein eigener Ausdruck'
    [void]$oldMap.AppendChild($customKey); [void]$oldMap.AppendChild($customValue)
    $upgradeList = Join-Path $upgrade 'autoreplace.xml'
    $oldDefaults.Save($upgradeList)
    Write-Utf8 (Join-Path $upgrade 'pfotenblick_schreibhilfe_v1.txt') 'installed package 4'
    Initialize $upgrade
    Assert ((File-Hash $upgradeProfile) -eq $upgradeProfileHash) 'Dictionary upgrade changed personal switches or preferences'
    $updated = Read-Xml $upgradeList
    $updatedList = $updated.SelectSingleNode('/llsd/array/map')
    $updatedMap = Value $updatedList 'replacements'
    Assert (!(Value $updatedMap 'kanst')) 'Upgrade restored a deleted v1 rule'
    Assert ((Value $updatedMap 'leuft').InnerText -eq 'Meine vorhandene Korrektur') 'Upgrade replaced an edited v1 rule'
    Assert ((Value $updatedMap 'mapf').InnerText -eq 'Mein eigener Ausdruck') 'Upgrade replaced an existing custom rule'
    Assert ((Value $updatedMap 'gevorten').InnerText -eq 'geworden') 'New screenshot typo not added during upgrade'
    Assert ((Value $updatedMap 'einzatz').InnerText -eq 'Einsatz') 'New noun correction not added during upgrade'
    Assert ((Value $updatedMap 'schnurbse').InnerText -eq 'schnurpse') 'Confirmed roleplay correction not added during upgrade'
    $removed = $updatedMap.SelectSingleNode("key[text()='gevorten']")
    [void]$updatedMap.RemoveChild($removed.SelectSingleNode('following-sibling::*[1]'))
    [void]$updatedMap.RemoveChild($removed)
    $updated.Save($upgradeList)
    $upgradeListHash = File-Hash $upgradeList
    Initialize $upgrade
    Assert ((File-Hash $upgradeList) -eq $upgradeListHash) 'Reinstall restored a deleted new rule'

    $clean = Join-Path $root 'new user'
    Initialize $clean
    Assert ([System.IO.File]::Exists((Join-Path $clean 'settings_pfotenblick.xml'))) 'New user profile not created'
    Assert (!(Test-Path (Join-Path $clean 'settings.xml'))) 'New original Firestorm settings file must not be created'

    $invalid = Join-Path $root 'malformed personal settings'
    Write-Utf8 (Join-Path $invalid 'autoreplace.xml') '<broken'
    $invalidHash = File-Hash (Join-Path $invalid 'autoreplace.xml')
    Initialize $invalid $false
    Assert ((File-Hash (Join-Path $invalid 'autoreplace.xml')) -eq $invalidHash) 'Malformed personal file was overwritten'
    Assert (!(Test-Path (Join-Path $invalid 'pfotenblick_schreibhilfe_v1.txt'))) 'Failed setup must not be marked complete'
    Assert (!(Test-Path (Join-Path $invalid 'settings_pfotenblick.xml'))) 'Partial profile was written after invalid input'
    Write-Output 'Writing profile tests passed: clean install, personal settings and priorities, umlauts, backups, package-4 rule upgrade, reinstall choices, invalid XML.'
} finally {
    if ([System.IO.Directory]::Exists($root)) { [System.IO.Directory]::Delete($root, $true) }
}
