param([string]$Build)
$ErrorActionPreference = 'Stop'
$root = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
$dir = Join-Path $root 'user_settings'
$account = Join-Path $root 'test_avatar'
$profilePath = Join-Path $dir 'settings_pfotenblick.xml'
function Invoke-Layout {
    powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File (Join-Path $Build 'initialize_writing.ps1') -InstallDir (Join-Path $Build 'payload') -UserSettingsDir $dir
    if ($LASTEXITCODE) { throw 'Profile migration failed' }
}
function ValueNode($doc,$key) {
    return ,$doc.SelectSingleNode("/llsd/map/key[text()='$key']/following-sibling::*[1]/key[text()='Value']/following-sibling::*[1]")
}
try {
    [void][IO.Directory]::CreateDirectory($account)
    [void][IO.Directory]::CreateDirectory($dir)
    [IO.File]::WriteAllText((Join-Path $account 'toolbars.xml'),'<toolbars/>')
    [IO.File]::WriteAllText($profilePath,'<llsd><map><key>ShowNavbarNavigationPanel</key><map><key>Value</key><integer>1</integer></map></map></llsd>')
    Invoke-Layout
    [xml]$doc = [IO.File]::ReadAllText($profilePath)
    if ((ValueNode $doc 'ShowNavbarNavigationPanel').InnerText -ne '0' -or
        (ValueNode $doc 'ResetToolbarSettings').InnerText -ne '1') { throw 'Wrong layout' }
    $saved = Join-Path $dir 'pfotenblick-layout30-backup/test_avatar/toolbars.xml'
    if ([IO.File]::ReadAllText($saved) -ne '<toolbars/>') { throw 'Missing backup' }
    $node = ValueNode $doc 'ResetToolbarSettings'
    $node.InnerText = '0'
    $doc.Save($profilePath)
    Invoke-Layout
    [xml]$doc = [IO.File]::ReadAllText($profilePath)
    if ((ValueNode $doc 'ResetToolbarSettings').InnerText -ne '0') { throw 'Repeated reset' }
    Write-Output 'Layout backup and one-time migration passed'
} finally { Remove-Item -Recurse -Force -LiteralPath $root }
