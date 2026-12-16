param(
    [Parameter(Mandatory=$true)][string]$InstallDir,
    [string]$UserSettingsDir
)
$ErrorActionPreference = 'Stop'

function Read-Llsd([string]$Path, [string]$Container) {
    $document = New-Object System.Xml.XmlDocument
    $document.PreserveWhitespace = $true
    if ([System.IO.File]::Exists($Path)) { $document.Load($Path) }
    else { $document.LoadXml("<llsd><$Container /></llsd>") }
    if (!$document.SelectSingleNode("/llsd/$Container")) { throw "Invalid settings structure: $Path" }
    return ,$document
}

function Map-Value($Map, [string]$Name) {
    return ,$Map.SelectSingleNode("key[text()='$Name']/following-sibling::*[1]")
}

function Set-Control($Document, [string]$Name, [string]$Type, [string]$Tag, [string]$Value) {
    $root = $Document.SelectSingleNode('/llsd/map')
    $control = Map-Value $root $Name
    if (!$control) {
        $key = $Document.CreateElement('key'); $key.InnerText = $Name
        [void]$root.AppendChild($key)
        $control = $Document.CreateElement('map'); [void]$root.AppendChild($control)
        foreach ($field in @(@('Type','string',$Type), @('Persist','integer','1'))) {
            $key = $Document.CreateElement('key'); $key.InnerText = $field[0]
            [void]$control.AppendChild($key)
            $node = $Document.CreateElement($field[1]); $node.InnerText = $field[2]
            [void]$control.AppendChild($node)
        }
    }
    if ($control.Name -ne 'map') { throw "Invalid control: $Name" }
    $old = Map-Value $control 'Value'
    $valueNode = $Document.CreateElement($Tag); $valueNode.InnerText = $Value
    if ($old) { [void]$control.ReplaceChild($valueNode, $old) }
    else {
        $key = $Document.CreateElement('key'); $key.InnerText = 'Value'
        [void]$control.AppendChild($key); [void]$control.AppendChild($valueNode)
    }
}

function Save-Atomic($Document, [string]$Path) {
    $temporary = $Path + '.pfotenblick-' + [Guid]::NewGuid().ToString('N') + '.tmp'
    $writer = $null
    try {
        $options = New-Object System.Xml.XmlWriterSettings
        $options.Encoding = New-Object System.Text.UTF8Encoding($false)
        $options.Indent = $true
        $writer = [System.Xml.XmlWriter]::Create($temporary, $options)
        $Document.Save($writer); $writer.Dispose(); $writer = $null
        if ([System.IO.File]::Exists($Path)) {
            $backup = $Path + '.pfotenblick-vor-schreibhilfe.bak'
            if (![System.IO.File]::Exists($backup)) { [System.IO.File]::Copy($Path, $backup) }
            [System.IO.File]::Replace($temporary, $Path, [NullString]::Value)
        } else { [System.IO.File]::Move($temporary, $Path) }
    } finally {
        if ($writer) { $writer.Dispose() }
        if ([System.IO.File]::Exists($temporary)) { [System.IO.File]::Delete($temporary) }
    }
}

function Update-ManagedCorrections([string]$Feature, [string]$SettingsDirectory) {
    $versionMarker = Join-Path $SettingsDirectory 'pfotenblick_korrekturen_v2.txt'
    if ([System.IO.File]::Exists($versionMarker)) { return }
    $replacementPath = Join-Path $SettingsDirectory 'autoreplace.xml'
    if (![System.IO.File]::Exists($replacementPath)) {
        # An existing user may have deliberately removed the correction file.
        Write-Output 'Vorhandene Auswahl ohne Korrekturliste bleibt erhalten.'
        return
    }
    $personal = Read-Llsd $replacementPath 'array'
    $defaults = Read-Llsd (Join-Path $Feature 'autoreplace_de.xml') 'array'
    $previous = Read-Llsd (Join-Path $Feature 'autoreplace_baseline_v1.xml') 'array'
    $defaultList = $defaults.SelectSingleNode('/llsd/array/map')
    $managedName = (Map-Value $defaultList 'name').InnerText
    $managed = $null
    foreach ($item in $personal.SelectNodes('/llsd/array/map')) {
        $name = Map-Value $item 'name'
        if ($name -and $name.InnerText -ceq $managedName) { $managed = $item; break }
    }
    if ($managed) {
        $previousList = $previous.SelectSingleNode('/llsd/array/map')
        $previousReplacements = Map-Value $previousList 'replacements'
        $oldKeys = @($previousReplacements.SelectNodes('key') | ForEach-Object { $_.InnerText })
        $current = Map-Value $managed 'replacements'
        $newDefaults = Map-Value $defaultList 'replacements'
        if (!$current -or $current.Name -ne 'map') { throw 'Invalid personal Pfotenblick correction list' }
        $added = 0
        foreach ($key in $newDefaults.SelectNodes('key')) {
            $word = $key.InnerText
            # Original keys intentionally removed or edited by the user remain
            # untouched. Only rules introduced after v1 are candidates.
            if ($oldKeys -ccontains $word) { continue }
            if ($current.SelectSingleNode("key[text()='$word']")) { continue }
            $value = $key.SelectSingleNode('following-sibling::*[1]')
            [void]$current.AppendChild($personal.ImportNode($key, $true))
            [void]$current.AppendChild($personal.ImportNode($value, $true))
            $added++
        }
        if ($added -gt 0) { Save-Atomic $personal $replacementPath }
        Write-Output "Neue bekannte Tippfehler eingerichtet: $added Schreibweisen. Eigene Regeln bleiben erhalten."
    } else { Write-Output 'Bewusst entfernte Pfotenblick-Liste wird nicht wieder eingefuegt.' }
    [System.IO.File]::WriteAllText($versionMarker, 'Pfotenblick Korrekturen 2', (New-Object System.Text.UTF8Encoding($false)))
}

try {
    if (!$UserSettingsDir) {
        $roaming = [Environment]::GetFolderPath([Environment+SpecialFolder]::ApplicationData)
        if (!$roaming) { throw 'Windows user settings folder is unavailable' }
        $UserSettingsDir = [System.IO.Path]::Combine($roaming, 'Firestorm_x64', 'user_settings')
    }
    $feature = Join-Path $InstallDir 'app_settings/pfotenblick'
    $marker = Join-Path $UserSettingsDir 'pfotenblick_schreibhilfe_v1.txt'
    if ([System.IO.File]::Exists($marker)) {
        Update-ManagedCorrections $feature $UserSettingsDir
        Write-Output 'Schreibhilfe bereits eingerichtet; deine Auswahl bleibt erhalten.'
        exit 0
    }

    $defaults = Read-Llsd (Join-Path $feature 'autoreplace_de.xml') 'array'
    $list = $defaults.SelectSingleNode('/llsd/array/map')
    if (!$list) { throw 'Bundled German correction list is missing' }
    $listName = (Map-Value $list 'name').InnerText
    if (!$listName) { throw 'Bundled correction list has no name' }

    $replacePath = Join-Path $UserSettingsDir 'autoreplace.xml'
    $replacement = Read-Llsd $replacePath 'array'
    $existing = $false
    foreach ($item in $replacement.SelectNodes('/llsd/array/map')) {
        $name = Map-Value $item 'name'
        if ($name -and $name.InnerText -ceq $listName) { $existing = $true }
    }
    if (!$existing) {
        [void]$replacement.SelectSingleNode('/llsd/array').AppendChild($replacement.ImportNode($list, $true))
    }

    # Pfotenblick gets its own settings file. Existing Firestorm settings are
    # copied once; the original settings.xml is never changed.
    $profilePath = Join-Path $UserSettingsDir 'settings_pfotenblick.xml'
    $inputPath = if ([System.IO.File]::Exists($profilePath)) { $profilePath }
                 else { Join-Path $UserSettingsDir 'settings.xml' }
    $writingProfile = Read-Llsd $inputPath 'map'
    Set-Control $writingProfile 'SpellCheck' 'Boolean' 'integer' '1'
    Set-Control $writingProfile 'AutoReplace' 'Boolean' 'integer' '1'
    Set-Control $writingProfile 'SpellCheckDictionary' 'String' 'string' 'Pfotenblick Deutsch,Second Life Glossary'
    $profileMap = $writingProfile.SelectSingleNode('/llsd/map')
    $settingsPointer = $profileMap.SelectSingleNode("key[text()='ClientSettingsFile']")
    if ($settingsPointer) {
        $pointerValue = Map-Value $profileMap 'ClientSettingsFile'
        if ($pointerValue) { [void]$profileMap.RemoveChild($pointerValue) }
        [void]$profileMap.RemoveChild($settingsPointer)
    }

    # A personal dictionary catalog takes precedence over the bundled catalog.
    # Extend it only if one already exists, retaining all its other entries.
    $catalogPath = Join-Path $UserSettingsDir 'dictionaries/dictionaries.xml'
    $catalog = $null; $catalogChanged = $false
    if ([System.IO.File]::Exists($catalogPath)) {
        $catalog = Read-Llsd $catalogPath 'array'
        $known = $false
        foreach ($entry in $catalog.SelectNodes('/llsd/array/map')) {
            $language = Map-Value $entry 'language'
            if ($language -and $language.InnerText -eq 'Pfotenblick Deutsch') { $known = $true }
        }
        if (!$known) {
            $entry = New-Object System.Xml.XmlDocument
            $entry.Load((Join-Path $feature 'dictionary_entry.xml'))
            [void]$catalog.SelectSingleNode('/llsd/array').AppendChild($catalog.ImportNode($entry.DocumentElement, $true))
            $catalogChanged = $true
        }
    }

    # All existing files are parsed before any user file is changed.
    [void][System.IO.Directory]::CreateDirectory($UserSettingsDir)
    if (!$existing) { Save-Atomic $replacement $replacePath }
    if ($catalogChanged) { Save-Atomic $catalog $catalogPath }
    Save-Atomic $writingProfile $profilePath
    [System.IO.File]::WriteAllText($marker, 'Pfotenblick Schreibhilfe 1: eingerichtet', (New-Object System.Text.UTF8Encoding($false)))
    Update-ManagedCorrections $feature $UserSettingsDir
    Write-Output 'Deutsche Schreibhilfe eingerichtet. Eigene Korrekturen und bisherige Einstellungen wurden erhalten.'
    exit 0
} catch {
    Write-Error $_ -ErrorAction Continue
    exit 1
}
