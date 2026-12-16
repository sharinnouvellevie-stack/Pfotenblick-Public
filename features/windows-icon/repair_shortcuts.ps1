param([string]$InstallDir)
$ErrorActionPreference = 'Stop'

function ConvertTo-PfotenblickFullPath([string]$Path) {
    if ([string]::IsNullOrWhiteSpace($Path)) { return '' }
    try { return [IO.Path]::GetFullPath([Environment]::ExpandEnvironmentVariables($Path.Trim().Trim('"'))).TrimEnd('\') }
    catch { return '' }
}

function Test-PfotenblickSamePath([string]$Left, [string]$Right) {
    $a = ConvertTo-PfotenblickFullPath $Left
    $b = ConvertTo-PfotenblickFullPath $Right
    return $a -and $b -and [string]::Equals($a, $b, [StringComparison]::OrdinalIgnoreCase)
}

function Test-PfotenblickIconLocation([string]$Location, [string]$IconPath) {
    if ($Location -notmatch '^\s*(.+?)\s*,\s*([+-]?\d+)\s*$') { return $false }
    $file = $Matches[1]
    $index = 0
    if (![int]::TryParse($Matches[2], [ref]$index) -or $index -ne 0) { return $false }
    return Test-PfotenblickSamePath $file $IconPath
}

function Get-PfotenblickShortcutPaths([string]$Directory) {
    $paths = @((Join-Path $Directory 'Pfotenblick.lnk'), (Join-Path $Directory 'FirestormOS-Pfotenblick.lnk'))
    foreach ($folderName in @('DesktopDirectory','CommonDesktopDirectory')) {
        $folder = [Environment]::GetFolderPath($folderName)
        if ($folder) {
            foreach ($name in @('Pfotenblick.lnk','FirestormOS-Pfotenblick.lnk')) { $paths += Join-Path $folder $name }
        }
    }
    foreach ($folderName in @('Programs','CommonPrograms')) {
        $folder = [Environment]::GetFolderPath($folderName)
        if ($folder) {
            foreach ($group in @('FirestormOS-Pfotenblick','Pfotenblick')) {
                foreach ($name in @('FirestormOS-Pfotenblick.lnk','Pfotenblick.lnk')) { $paths += Join-Path $folder ($group + '/' + $name) }
            }
        }
    }
    # Include only the reserved migration names, never arbitrary user labels.
    $folders = @($paths | ForEach-Object { Split-Path -Parent $_ } | Select-Object -Unique)
    foreach ($folder in $folders) {
        if (Test-Path -LiteralPath $folder -PathType Container) {
            $paths += @(Get-ChildItem -LiteralPath $folder -Filter 'Pfotenblick (bisheriger Start*).lnk' -File -ErrorAction SilentlyContinue | Select-Object -ExpandProperty FullName)
        }
    }
    return @($paths | Select-Object -Unique)
}

function Rename-PfotenblickLegacyShortcut([string]$Path, $Shell, $Link) {
    if ([IO.Path]::GetFileName($Path) -ine 'FirestormOS-Pfotenblick.lnk') { return 'Unchanged' }
    $folder = Split-Path -Parent $Path
    # Never overwrite another installation or lose distinct launch options.
    for ($index = 0; $index -lt 100; $index++) {
        $name = if ($index -eq 0) { 'Pfotenblick.lnk' }
                elseif ($index -eq 1) { 'Pfotenblick (bisheriger Start).lnk' }
                else { "Pfotenblick (bisheriger Start $index).lnk" }
        $destination = Join-Path $folder $name
        if (!(Test-Path -LiteralPath $destination)) {
            Move-Item -LiteralPath $Path -Destination $destination -ErrorAction Stop
            return 'Renamed'
        }
        $existing = $Shell.CreateShortcut($destination)
        $same = Test-PfotenblickSamePath $existing.TargetPath $Link.TargetPath
        foreach ($property in @('Arguments','WorkingDirectory','Description','Hotkey','WindowStyle')) {
            if ([string]$existing.$property -cne [string]$Link.$property) { $same = $false }
        }
        if ($same) {
            Remove-Item -LiteralPath $Path -ErrorAction Stop
            return 'DuplicateRemoved'
        }
    }
    throw 'No free name for the existing Pfotenblick shortcut'
}

function Repair-PfotenblickShortcutIcons {
    [CmdletBinding()]
    param([Parameter(Mandatory=$true)][string]$Directory, [string[]]$CandidatePaths)
    $manifest = Get-Content -Raw -LiteralPath (Join-Path $Directory 'pfotenblick-package.json') | ConvertFrom-Json
    if ($manifest.app_icon.file_name -notmatch '^Pfotenblick-Katze-[a-f0-9]{12}\.ico$') { throw 'Unexpected cat icon filename' }
    $viewer = Join-Path $Directory $manifest.viewer
    $icon = Join-Path $Directory $manifest.app_icon.file_name
    if (!(Test-Path -LiteralPath $viewer -PathType Leaf) -or !(Test-Path -LiteralPath $icon -PathType Leaf)) {
        throw 'Required viewer or cat icon is missing'
    }
    $mainPath = Join-Path $Directory 'Pfotenblick.lnk'
    $paths = if ($PSBoundParameters.ContainsKey('CandidatePaths')) { @($mainPath) + $CandidatePaths } else { Get-PfotenblickShortcutPaths $Directory }
    $shell = New-Object -ComObject WScript.Shell
    $repaired = 0; $alreadyCorrect = 0; $foreign = 0; $warnings = 0; $renamed = 0; $duplicatesRemoved = 0
    foreach ($path in ($paths | Select-Object -Unique)) {
        if (!(Test-Path -LiteralPath $path -PathType Leaf)) { continue }
        if ([IO.Path]::GetExtension($path) -ine '.lnk') { continue }
        try {
            $link = $shell.CreateShortcut($path)
            # Never rewrite another viewer installation, even with the same link name.
            if (!(Test-PfotenblickSamePath $link.TargetPath $viewer)) { $foreign++; continue }
            if (Test-PfotenblickIconLocation $link.IconLocation $icon) { $alreadyCorrect++ }
            else {
                $oldArguments = $link.Arguments
                $oldDirectory = $link.WorkingDirectory
                $link.IconLocation = $icon + ',0'
                $link.Save()
                $saved = $shell.CreateShortcut($path)
                if (!(Test-PfotenblickIconLocation $saved.IconLocation $icon) -or
                    $saved.Arguments -cne $oldArguments -or $saved.WorkingDirectory -cne $oldDirectory) {
                    throw 'Shortcut did not retain the corrected icon and existing launch options'
                }
                $repaired++
            }
            if ($manifest.package -ge 21) {
                $nameResult = Rename-PfotenblickLegacyShortcut $path $shell $link
                if ($nameResult -eq 'Renamed') { $renamed++ }
                if ($nameResult -eq 'DuplicateRemoved') { $duplicatesRemoved++ }
            }
        } catch {
            if (Test-PfotenblickSamePath $path $mainPath) { throw }
            # An optional old shared/read-only link cannot invalidate the new launcher.
            $warnings++
            Write-Warning "Older shortcut could not be updated: $path ($($_.Exception.Message))"
        }
    }
    if (!(Test-Path -LiteralPath $mainPath -PathType Leaf)) { throw 'The installed Pfotenblick launcher is missing' }
    $main = $shell.CreateShortcut($mainPath)
    if (!(Test-PfotenblickSamePath $main.TargetPath $viewer) -or
        !(Test-PfotenblickSamePath $main.WorkingDirectory $Directory) -or
        $main.Arguments -cne $manifest.launch_arguments -or !(Test-PfotenblickIconLocation $main.IconLocation $icon)) {
        throw 'The installed Pfotenblick launcher is not valid'
    }
    return [PSCustomObject]@{ Repaired=$repaired; AlreadyCorrect=$alreadyCorrect; OtherInstallations=$foreign; Warnings=$warnings; Renamed=$renamed; DuplicatesRemoved=$duplicatesRemoved }
}

if ($MyInvocation.InvocationName -ne '.') {
    try {
        if (!$InstallDir) { throw 'InstallDir is required' }
        $result = Repair-PfotenblickShortcutIcons -Directory $InstallDir
        Write-Output "Pfotenblick shortcuts: repaired=$($result.Repaired), correct=$($result.AlreadyCorrect), renamed=$($result.Renamed), duplicates removed=$($result.DuplicatesRemoved), other installations unchanged=$($result.OtherInstallations), warnings=$($result.Warnings)"
        exit 0
    } catch { Write-Error $_ -ErrorAction Continue; exit 1 }
}
