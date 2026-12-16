function Install-PfotenblickLayout([string]$Directory) {
    $marker = Join-Path $Directory 'pfotenblick-layout30.txt'
    if ([IO.File]::Exists($marker)) { return }
    $path = Join-Path $Directory 'settings_pfotenblick.xml'
    $doc = Read-Llsd $path 'map'
    $backup = Join-Path $Directory 'pfotenblick-layout30-backup'
    [void][IO.Directory]::CreateDirectory($backup)
    $original = Join-Path $backup 'settings_pfotenblick.xml'
    if ([IO.File]::Exists($path) -and ![IO.File]::Exists($original)) {
        [IO.File]::Copy($path,$original)
    }
    # The viewer itself writes toolbars.xml on exit for the first account to log in.
    $parent = [IO.Directory]::GetParent($Directory).FullName
    foreach ($account in Get-ChildItem -LiteralPath $parent -Directory) {
        if ($account.Attributes -band [IO.FileAttributes]::ReparsePoint) { continue }
        $file = Join-Path $account.FullName 'toolbars.xml'
        if (![IO.File]::Exists($file)) { continue }
        if ([IO.File]::GetAttributes($file) -band [IO.FileAttributes]::ReparsePoint) { continue }
        $target = Join-Path $backup $account.Name
        [void][IO.Directory]::CreateDirectory($target)
        $saved = Join-Path $target 'toolbars.xml'
        if (![IO.File]::Exists($saved)) { [IO.File]::Copy($file,$saved) }
    }
    foreach ($key in @('ShowNavbarFavoritesPanel','ShowNavbarNavigationPanel',
        'FSInternalShowNavbarFavoritesPanel','FSInternalShowNavbarNavigationPanel',
        'UseDebugMenus','QAMode','MenuSearch','floater_vis_moveview','floater_vis_camera',
        'floater_vis_fs_camera_small','AutohideChatBar')) {
        Set-Control $doc $key 'Boolean' 'integer' '0'
    }
    foreach ($key in @('ShowMenuBarLocation','ResetToolbarSettings')) {
        Set-Control $doc $key 'Boolean' 'integer' '1'
    }
    Save-Atomic $doc $path
    [IO.File]::WriteAllText($marker,'Pfotenblick 30')
}
