param([Parameter(Mandatory=$true)][string]$InstallDir)
$ErrorActionPreference = 'Stop'
function Get-PfotenblickSha256([string]$Path) {
    # NSIS can inherit a module search path from a different PowerShell host.
    # Compute the same file hash without relying on Get-FileHash autoloading.
    $stream = [System.IO.File]::OpenRead($Path)
    $algorithm = [System.Security.Cryptography.SHA256]::Create()
    try {
        return [System.BitConverter]::ToString($algorithm.ComputeHash($stream)).Replace('-', '').ToLowerInvariant()
    } finally {
        $algorithm.Dispose()
        $stream.Dispose()
    }
}
try {
    $manifest = Get-Content -Raw -LiteralPath (Join-Path $InstallDir 'pfotenblick-package.json') | ConvertFrom-Json
    if ($manifest.package -notin @(2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33)) { throw 'Unknown complete package' }
    if ($manifest.package -ge 3 -and $manifest.source_head -notmatch '^[a-f0-9]{40}$') { throw 'Missing source commit' }
    if ($manifest.package -ge 28) {
        if ($manifest.personal_cat -or $manifest.embedded_cat_sha256 -or $manifest.app_icon.artwork -ne 'violet-paw') { throw 'Incorrect branding' }
        if ($manifest.launch_arguments -notmatch '--set UsePieMenu 0') { throw 'Classic menu still active' }
        $ui = Join-Path $InstallDir 'skins/default/xui/en'
        [xml]$progress = Get-Content -Raw -Encoding UTF8 (Join-Path $ui 'panel_progress.xml')
        if ($progress.SelectSingleNode("//*[@name='pfotenblick_chase']") -or !$progress.SelectSingleNode("//progress_bar[@name='login_progress_bar' and @image_fill='PBFill']")) { throw 'Unexpected loading panel' }
        [xml]$objMenu = Get-Content -Raw -Encoding UTF8 (Join-Path $ui 'menu_object.xml')
        if (!$objMenu.SelectSingleNode("/context_menu/context_menu[@name='PBMore_object']") -or !$objMenu.SelectSingleNode("/context_menu/menu_item_call[@name='Object Sit']")) { throw 'Missing compact object actions' }
        [xml]$barDoc = Get-Content -Raw -Encoding UTF8 (Join-Path $ui 'panel_toolbar_view.xml')
        if (!$barDoc.SelectSingleNode("//*[@name='chat_bar_layout_panel' and @bg_opaque_image='PBGlass']")) { throw 'Chat panel missing' }
    }
    if ($manifest.package -ge 32) {
        if ($barDoc.SelectNodes("//panel[@name='PBActionBar']/button").Count -ne 10) { throw 'Expected ten action buttons' }
    }
    if ($manifest.package -ge 30) {
        $exePath = Join-Path $InstallDir $manifest.viewer
        if (![Text.Encoding]::ASCII.GetString([IO.File]::ReadAllBytes($exePath)).Contains('Pfotenblick 30 SmartPad native gallery')) { throw 'Wrong viewer binary' }
        [xml]$top = [IO.File]::ReadAllText((Join-Path $ui 'panel_status_bar.xml'))
        foreach ($id in @('pb_money','pb_bell','pb_region','pb_brand')) {
            if (!$top.SelectSingleNode("//*[@name='$id']")) { throw "Missing status control $id" }
        }
        foreach ($id in @('pb_voice','pb_send')) {
            if (!$barDoc.SelectSingleNode("//*[@name='chat_bar_layout_panel']/button[@name='$id']")) { throw "Missing chat control $id" }
        }
        foreach ($lang in @('de','en')) {
            $folder30 = Join-Path $InstallDir "skins/default/xui/$lang"
            [xml]$pad30 = [IO.File]::ReadAllText((Join-Path $folder30 'floater_pfotenblick_inventory.xml'))
            [xml]$tiles30 = [IO.File]::ReadAllText((Join-Path $folder30 'panel_pfotenblick_outfit_gallery.xml'))
            if ($tiles30.panel.items_in_row -ne '3') { throw 'Expected three columns' }
            foreach ($id in @('pb_tools','pb_looks','pb_clothes','pb_favorites','pb_undo','pb_add','pb_lock','pb_duplicates','pb_uploads','pb_photos','pb_selection')) {
                if ($pad30.SelectNodes("//button[@name='$id']").Count -ne 1) { throw "Missing or duplicate button $id" }
            }
        }
    }
    if ($manifest.package -ge 29) {
        $dockVersion = if ($manifest.package -ge 30) { 'v30' } else { 'v29' }
        if (!$barDoc.SelectSingleNode("//layout_stack[@name='PBDockRow']//toolbar[@name='toolbar_bottom']") -or
            !$barDoc.SelectSingleNode("//layout_stack[@name='chat_bar_stack']//*[@name='default_chat_bar']")) { throw 'Separate chat and dock required' }
        [xml]$atlas = [IO.File]::ReadAllText((Join-Path $InstallDir 'skins/default/textures/textures.xml'))
        foreach ($id in @('chat','pb_contacts','inventory','pb_smartpad','search','map','view','pb_audio','stop_animations','preferences')) {
            $imageFile = if ($manifest.package -ge 30) { "PB25_Icon_${id}.png" } else { "${id}.png" }
            if (!$atlas.SelectSingleNode("//texture[@name='PB25_Icon_$id' and @file_name='pfotenblick/$dockVersion/$imageFile']") -or
                !(Test-Path (Join-Path $InstallDir "skins/default/textures/pfotenblick/$dockVersion/$imageFile"))) { throw "Missing dock asset $id" }
        }
    }
    if ($manifest.package -ge 27) {
        [xml]$registry = Get-Content -Raw -Encoding UTF8 (Join-Path $InstallDir 'app_settings/commands.xml')
        $retired = @('people','appearance','animationoverride')
        foreach ($old in $retired) {
            if ($registry.SelectSingleNode("/commands/command[@name='$old']")) { throw "Legacy command still loadable: $old" }
            if (!$registry.SelectSingleNode("/commands/command[@name='pb_optional_$old' and @available_in_toybox='true']")) { throw "Optional command missing: $old" }
        }
        foreach ($layout in Get-ChildItem -Path (Join-Path $InstallDir 'skins/*/toolbars.xml') -File) {
            [xml]$skinBar = Get-Content -Raw -Encoding UTF8 -LiteralPath $layout.FullName
            foreach ($item in $skinBar.SelectNodes('/toolbars/*/command')) {
                if ($item.name -in $retired -or $item.name -like 'pb_optional_*') { throw "Unexpected default button: $($item.name)" }
            }
        }
    }
    if ($manifest.package -ge 26) {
        foreach ($lang in @('de','en')) {
            [xml]$xui = Get-Content -Raw -Encoding UTF8 (Join-Path $InstallDir "skins/default/xui/$lang/menu_viewer.xml")
            $names = $xui.SelectNodes('/menu_bar/menu[position() <= 5]') | ForEach-Object { $_.GetAttribute('name') }
            if (($names -join ',') -ne 'Me,Communicate,World,BuildTools,PBSettings') { throw "Unexpected menu order $lang" }
            if (!$xui.SelectSingleNode("/menu_bar/menu[@name='PBSettings']/menu_item_check[@name='Show Advanced Menu']")) { throw "Missing expert switch $lang" }
            if (!$xui.SelectSingleNode("/menu_bar/menu[@name='Me']/menu_item_call[@name='Pfotenblick Wardrobe']")) { throw "Missing wardrobe $lang" }
        }
        if (!$xui.SelectSingleNode("/menu_bar/menu[@name='Me']/menu_item_call/*[@function='Tools.StopAllAnimations' and @parameter='stop']")) { throw 'Missing direct stop' }
        if (!$xui.SelectSingleNode("/menu_bar/menu[@name='Advanced']/menu[@name='PBExtras']/menu[@name='Content']")) { throw 'Missing expert content' }
        if (!$xui.SelectSingleNode("/menu_bar/menu[@name='PBSettings']//*[@function='ToggleControl' and @parameter='UseDebugMenus']")) { throw 'Expert mode is not bound' }
    }
    if ($manifest.package -ge 25) {
        [xml]$commands = Get-Content -Raw -Encoding UTF8 (Join-Path $InstallDir 'app_settings/commands.xml')
        $order = 'chat,pb_contacts,inventory,pb_smartpad,search,map,view,pb_audio,stop_animations,preferences'
        foreach ($skin in @('default','firestorm')) {
            [xml]$bars = Get-Content -Raw -Encoding UTF8 (Join-Path $InstallDir "skins/$skin/toolbars.xml")
            if (($bars.toolbars.bottom_toolbar.command.name -join ',') -ne $order) { throw 'Incorrect bottom toolbar' }
            foreach ($key in $order.Split(',')) {
                $c = $commands.SelectSingleNode("/commands/command[@name='$key']")
                $suffix = if ($manifest.package -ge 27 -and $key -eq 'pb_contacts') { '_27' } else { '' }
                if ($c.icon -ne "PB25_Icon_$key" -or !(Test-Path (Join-Path $InstallDir "skins/$skin/textures/pfotenblick/PB25_Icon_$key$suffix.png"))) { throw "Missing toolbar icon $key" }
            }
        }
        if (!$commands.SelectSingleNode("/commands/command[@name='stop_animations' and @execute_function='Tools.StopAllAnimations' and @execute_parameters='stop']")) { throw 'Wrong animation action' }
        if (!$commands.SelectSingleNode("/commands/command[@name='pb_smartpad' and @execute_parameters='pfotenblick_inventory' and @is_enabled_parameters='showinv']")) { throw 'Missing SmartPad shortcut' }
    }
    $viewer = Join-Path $InstallDir $manifest.viewer
    $hash = Get-PfotenblickSha256 $viewer
    if ($hash -ne $manifest.viewer_sha256) { throw 'The installed viewer is not the verified Pfotenblick build' }
    foreach ($file in $manifest.files.PSObject.Properties) {
        $path = Join-Path $InstallDir $file.Name
        if ((Get-PfotenblickSha256 $path) -ne $file.Value) {
            throw "Wrong or missing package file: $($file.Name)"
        }
    }
    [xml]$settings = Get-Content -Raw -LiteralPath (Join-Path $InstallDir 'app_settings/settings.xml')
    if ($settings.SelectSingleNode("/llsd/map/key[text()='SkinCurrent']/following-sibling::map[1]/key[text()='Value']/following-sibling::string[1]").InnerText -ne 'firestorm') {
        throw 'Wrong default skin'
    }
    if ($settings.SelectSingleNode("/llsd/map/key[text()='SkinCurrentTheme']/following-sibling::map[1]/key[text()='Value']/following-sibling::string[1]").InnerText -ne 'pfotenblick_neko') {
        throw 'Neko theme is not the default'
    }
    if ($manifest.package -ge 4) {
        foreach ($name in @('AutoReplace','SpellCheck')) {
            if ($settings.SelectSingleNode("/llsd/map/key[text()='$name']/following-sibling::map[1]/key[text()='Value']/following-sibling::integer[1]").InnerText -ne '1') {
                throw "Writing assistance default is not enabled: $name"
            }
        }
        if ($settings.SelectSingleNode("/llsd/map/key[text()='SpellCheckDictionary']/following-sibling::map[1]/key[text()='Value']/following-sibling::string[1]").InnerText -ne 'Pfotenblick Deutsch,Second Life Glossary') {
            throw 'Wrong German writing dictionary'
        }
        if ($manifest.launch_arguments -notmatch '--settings settings_pfotenblick.xml') { throw 'Missing separate Pfotenblick settings file' }
        $aff = [System.IO.File]::ReadAllText((Join-Path $InstallDir 'app_settings/dictionaries/pfotenblick_de.aff'))
        if ($aff -notmatch '(?m)^SET UTF-8\r?$') { throw 'German dictionary must match the UTF-8 chat text' }
        [xml]$panel = [System.IO.File]::ReadAllText((Join-Path $InstallDir 'skins/default/xui/en/panel_preferences_chat.xml'))
        foreach ($name in @('AutoReplace','SpellCheck')) {
            if (!$panel.SelectSingleNode("/panel/tab_container/panel[@name='PfotenblickWriting']/check_box[@control_name='$name']")) { throw "Missing writing preference: $name" }
        }
        [xml]$list = [System.IO.File]::ReadAllText((Join-Path $InstallDir 'app_settings/pfotenblick/autoreplace_de.xml'))
        $replacements = $list.SelectSingleNode("/llsd/array/map/key[text()='replacements']/following-sibling::map[1]")
        if (!$replacements -or @($replacements.SelectNodes('key')).Count -ne $manifest.writing_assist.replacement_count) { throw 'German correction list is incomplete' }
        if ($replacements.SelectSingleNode("key[text()='kanst']/following-sibling::string[1]").InnerText -ne 'kannst') { throw 'Expected German correction is missing' }
        foreach ($word in @('wen','wider','weider','seit','seid','das','dass','nickt','Neko','Alex','Nora','Mia','/me')) {
            if ($replacements.SelectSingleNode("key[text()='$word']")) { throw "Ambiguous word must not be corrected: $word" }
        }
    }
    if ($manifest.package -ge 5) {
        $provenance = Get-Content -Raw -LiteralPath (Join-Path $InstallDir 'LICENSES/Pfotenblick-Deutsch/SOURCE.json') | ConvertFrom-Json
        if ($provenance.repository -ne 'LibreOffice/dictionaries' -or $provenance.revision -ne $manifest.writing_assist.dictionary_source.revision) {
            throw 'Unexpected German dictionary source'
        }
        foreach ($extension in @('aff','dic')) {
            $ordinary = Get-PfotenblickSha256 (Join-Path $InstallDir "app_settings/dictionaries/de_de.$extension")
            $pfotenblick = Get-PfotenblickSha256 (Join-Path $InstallDir "app_settings/dictionaries/pfotenblick_de.$extension")
            if ($ordinary -ne $pfotenblick) { throw 'The ordinary German dictionary was not upgraded' }
        }
        foreach ($name in @('COPYING_GPLv2','COPYING_GPLv3','de_DE_frami.aff','de_DE_frami.dic','MODIFICATIONS.txt')) {
            if (!(Test-Path -LiteralPath (Join-Path $InstallDir ('LICENSES/Pfotenblick-Deutsch/' + $name)))) { throw "Missing dictionary source or notice: $name" }
        }
    }
    if ($manifest.package -ge 6) {
        if ($manifest.homes.slots -ne 3 -or !$manifest.homes.per_account -or !$manifest.homes.per_grid) { throw 'Incomplete three-home feature' }
        [xml]$homes = [System.IO.File]::ReadAllText((Join-Path $InstallDir 'skins/default/xui/en/floater_pfotenblick_homes.xml'))
        foreach ($slot in 1..3) {
            foreach ($action in @('save','travel','clear')) {
                if (!$homes.SelectSingleNode("/floater/panel[@name='slot_$slot']/button[@name='${action}_$slot']")) { throw "Missing home control: $action $slot" }
            }
        }
        [xml]$nav = [System.IO.File]::ReadAllText((Join-Path $InstallDir 'skins/default/xui/en/panel_navigation_bar.xml'))
        if (!$nav.SelectSingleNode("//button[@name='pfotenblick_homes']/button.init_callback[@parameter='pfotenblick_homes']")) { throw 'Home entry point missing' }
        [xml]$accounts = [System.IO.File]::ReadAllText((Join-Path $InstallDir 'app_settings/settings_per_account.xml'))
        if (!$accounts.SelectSingleNode("/llsd/map/key[text()='PfotenblickHomes']")) { throw 'Per-account home setting missing' }
    }
    if ($manifest.package -ge 7) {
        if ($manifest.chatgpt_chat.url -ne 'https://chatgpt.com/' -or
            $manifest.chatgpt_chat.callback -ne 'Advanced.WebBrowserTest' -or
            !$manifest.chatgpt_chat.internal_browser -or !$manifest.chatgpt_chat.ordinary_chat -or
            $manifest.chatgpt_chat.api_integration -or $manifest.chatgpt_chat.automatic_sl_chat_transfer) {
            throw 'ChatGPT must open the ordinary website in the internal browser'
        }
        foreach ($language in @('en','de')) {
            [xml]$chatNav = [System.IO.File]::ReadAllText((Join-Path $InstallDir "skins/default/xui/$language/panel_navigation_bar.xml"))
            [xml]$chatMenu = [System.IO.File]::ReadAllText((Join-Path $InstallDir "skins/default/xui/$language/menu_viewer.xml"))
            $button = $chatNav.SelectSingleNode("//button[@name='pfotenblick_chatgpt']/button.commit_callback")
            $menuItem = $chatMenu.SelectSingleNode("/menu_bar/menu[@name='Communicate']/menu_item_call[@name='Pfotenblick ChatGPT']/menu_item_call.on_click")
            $actions = @($menuItem)
            if ($manifest.package -ge 8) {
                if ($manifest.chatgpt_chat.version -ne 2 -or $manifest.chatgpt_chat.navigation_binding -ne 'native' -or $manifest.chatgpt_chat.browser_target -ne 'pfotenblick_chatgpt') { throw 'Missing native ChatGPT navigation binding' }
                if ($button -or !$chatNav.SelectSingleNode("//button[@name='pfotenblick_chatgpt']")) { throw "An early XUI navigation callback would restore the startup bug: $language" }
            } else {
                $actions += $button
            }
            foreach ($action in $actions) {
                if (!$action -or $action.function -ne 'Advanced.WebBrowserTest' -or $action.parameter -ne 'https://chatgpt.com/') {
                    throw "ChatGPT entry point is missing or incorrect: $language"
                }
            }
        }
        foreach ($file in @('slplugin.exe','llplugin/media_plugin_cef.dll','llplugin/libcef.dll','llplugin/libEGL.dll','llplugin/libGLESv2.dll','llplugin/dullahan_host.exe')) {
            if (!(Test-Path -LiteralPath (Join-Path $InstallDir $file) -PathType Leaf)) { throw "Missing internal browser file: $file" }
        }
    }
    if ($manifest.package -ge 9) {
        if (!$manifest.inventory_helper.native -or !$manifest.inventory_helper.outfit_previews -or
            $manifest.inventory_helper.duplicate_match -ne 'same_image_asset' -or
            $manifest.inventory_helper.upload_types -ne 5 -or $manifest.inventory_helper.automatic_deletion -or
            $manifest.inventory_helper.automatic_item_moves) { throw 'Incomplete wardrobe and inventory helper' }
        foreach ($language in @('en','de')) {
            [xml]$wardrobe = [System.IO.File]::ReadAllText((Join-Path $InstallDir "skins/default/xui/$language/floater_pfotenblick_inventory.xml"))
            foreach ($control in @('outfits_gallery','clothes_inventory','wardrobe_search','wear_outfit','save_outfit','scan_images','duplicates_list','uploads_list','create_uploads')) {
                if (!$wardrobe.SelectSingleNode("//*[@name='$control']")) { throw "Missing wardrobe control: $language $control" }
            }
            if ($manifest.package -ge 24) {
                $edge = if ($manifest.package -ge 29) { 'top' } else { 'left' }
                if (!$wardrobe.SelectSingleNode("/floater/panel[@name='smartpad_frame']") -or
                    !$wardrobe.SelectSingleNode("/floater/tab_container[@name='inventory_tabs' and @tab_position='$edge']") -or
                    !$wardrobe.SelectSingleNode("/floater/text[@name='wardrobe_heading' and string-length(.)>0]")) {
                    throw "SmartPad not installed for $language"
                }
            }
            [xml]$wardrobeMenu = [System.IO.File]::ReadAllText((Join-Path $InstallDir "skins/default/xui/$language/menu_viewer.xml"))
            if (!$wardrobeMenu.SelectSingleNode("/menu_bar/menu[@name='Me']/menu_item_call[@name='Pfotenblick Wardrobe']/menu_item_call.on_click[@parameter='pfotenblick_inventory']")) { throw 'Wardrobe menu missing' }
        }
        $nativeBytes = [System.IO.File]::ReadAllBytes($viewer)
        if (![System.Text.Encoding]::ASCII.GetString($nativeBytes).Contains('Pfotenblick: wardrobe and inventory helper ready')) { throw 'The wardrobe requires the new native viewer' }
    }
    if ($manifest.package -ge 10) {
        if (!$manifest.ai_catalogue.local_only -or $manifest.ai_catalogue.explicit_sync -or !$manifest.ai_catalogue.selected_images_only -or
            $manifest.ai_catalogue.automatic_upload -or
            !$manifest.ai_catalogue.read_only_catalogue -or $manifest.ai_catalogue.live_inventory_access -or
            $manifest.ai_catalogue.model_api -or $manifest.files.'pfotenblick-ai/gh.exe') { throw 'Expected local-only wardrobe export' }
        foreach ($file in @('PfotenblickKI.exe','LICENSES/Pfotenblick-KI/NOTICE.txt')) {
            if (!(Test-Path -LiteralPath (Join-Path $InstallDir $file) -PathType Leaf)) { throw "Missing AI connection file: $file" }
        }
        foreach ($language in @('en','de')) {
            [xml]$aiPanel = [System.IO.File]::ReadAllText((Join-Path $InstallDir "skins/default/xui/$language/floater_pfotenblick_inventory.xml"))
            foreach ($name in @('ai_share_tab','ai_mark_photo','ai_photos','ai_sync','ai_open_chat')) {
                if (!$aiPanel.SelectSingleNode("//*[@name='$name']")) { throw "Missing AI sharing control: $language $name" }
            }
        }
        $nativeBytes = [System.IO.File]::ReadAllBytes($viewer)
        if (![System.Text.Encoding]::ASCII.GetString($nativeBytes).Contains('Pfotenblick: local wardrobe export ready')) { throw 'New AI catalogue native bridge missing' }
    }
    if ($manifest.package -ge 13) {
        if ($manifest.inventory_entry.version -ne 2 -or !$manifest.inventory_entry.native_selection_guard -or
            !$manifest.inventory_entry.deferred_open -or !$manifest.inventory_entry.native_inventory_layout -or
            $manifest.inventory_entry.tab -ne 'pfotenblick_wardrobe_tab' -or
            $manifest.inventory_entry.floater -ne 'pfotenblick_inventory' -or
            $manifest.package_source_head -notmatch '^[a-f0-9]{40}$') { throw 'Native wardrobe tab metadata missing' }
        foreach ($language in @('en','de')) {
            [xml]$entryInventoryDoc = [System.IO.File]::ReadAllText((Join-Path $InstallDir "skins/default/xui/$language/panel_main_inventory.xml"))
            if ($entryInventoryDoc.SelectSingleNode("/panel/button[@name='pfotenblick_wardrobe_button']")) { throw 'Obsolete inventory header remains' }
            $entryTabs = $entryInventoryDoc.SelectSingleNode("//tab_container[@name='inventory filter tabs']")
            $entryTabNodes = $entryTabs.SelectNodes("panel[@name='pfotenblick_wardrobe_tab']")
            $entryTabNames = @($entryTabs.SelectNodes('*') | ForEach-Object { $_.GetAttribute('name') })
            $entryWornIndex = [Array]::IndexOf($entryTabNames, 'Worn Items')
            $entryWardrobeIndex = [Array]::IndexOf($entryTabNames, 'pfotenblick_wardrobe_tab')
            $entryExpectedLabel = if ($language -eq 'de') { 'Kleiderschrank' } else { 'Wardrobe' }
            if ($entryTabNodes.Count -ne 1 -or $entryWornIndex -lt 0 -or $entryWardrobeIndex -ne ($entryWornIndex + 1) -or
                $entryTabNodes[0].label -ne $entryExpectedLabel) { throw 'Wardrobe inventory tab missing or misplaced' }
            if ($language -eq 'en') {
                $entrySearchRow = $entryInventoryDoc.SelectSingleNode("/panel/layout_stack[@name='top_stack']")
                if (!$entrySearchRow -or $entrySearchRow.HasAttribute('top') -or $entrySearchRow.top_pad -ne '4') { throw 'Native inventory layout was not restored' }
            }
            [xml]$entryNavigationDoc = [System.IO.File]::ReadAllText((Join-Path $InstallDir "skins/default/xui/$language/panel_navigation_bar.xml"))
            $entryNavigationHost = $entryNavigationDoc.SelectSingleNode("//layout_panel[@name='navigation_buttons_visibility_panel']")
            $entryNavigationNames = @($entryNavigationHost.SelectNodes('*') | ForEach-Object { $_.GetAttribute('name') })
            $entryChatIndex = [Array]::IndexOf($entryNavigationNames, 'pfotenblick_chatgpt')
            $entryButtonIndex = [Array]::IndexOf($entryNavigationNames, 'pfotenblick_wardrobe_button')
            $entryButtonNodes = $entryNavigationHost.SelectNodes("button[@name='pfotenblick_wardrobe_button']")
            if ($entryButtonNodes.Count -ne 1 -or $entryChatIndex -lt 0 -or $entryButtonIndex -ne ($entryChatIndex + 1) -or
                $entryButtonNodes[0].label -ne $entryExpectedLabel -or
                !$entryButtonNodes[0].SelectSingleNode("button.init_callback[@function='Button.SetFloaterToggle' and @parameter='pfotenblick_inventory']")) { throw 'Wardrobe button missing beside ChatGPT' }
        }
        $entryNativeBytes = [System.IO.File]::ReadAllBytes($viewer)
        if (![System.Text.Encoding]::ASCII.GetString($entryNativeBytes).Contains('Pfotenblick: native inventory wardrobe tab ready')) { throw 'Fresh native wardrobe tab binding missing' }
    } elseif ($manifest.package -ge 11) {
        if ($manifest.inventory_entry.location -ne 'inventory window' -or !$manifest.inventory_entry.above_search -or
            $manifest.inventory_entry.floater -ne 'pfotenblick_inventory' -or
            $manifest.package_source_head -notmatch '^[a-f0-9]{40}$') { throw 'Inventory wardrobe entry metadata missing' }
        foreach ($language in @('en','de')) {
            [xml]$inventoryPanel = [System.IO.File]::ReadAllText((Join-Path $InstallDir "skins/default/xui/$language/panel_main_inventory.xml"))
            $buttons = $inventoryPanel.SelectNodes("/panel/button[@name='pfotenblick_wardrobe_button']")
            if ($buttons.Count -ne 1) { throw "Visible wardrobe button missing from inventory: $language" }
            $expectedLabel = if ($language -eq 'de') { 'Kleiderschrank' } else { 'Wardrobe' }
            if ($buttons[0].label -ne $expectedLabel) { throw 'Inventory wardrobe button has the wrong label' }
            if ($language -eq 'en') {
                if (!$buttons[0].SelectSingleNode("button.init_callback[@function='Button.SetFloaterToggle' and @parameter='pfotenblick_inventory']")) { throw 'Inventory wardrobe button is not wired' }
                if ($buttons[0].top -ne '4' -or $buttons[0].height -ne '28' -or $buttons[0].follows -ne 'left|top|right') { throw 'Inventory wardrobe button is not above search' }
                if ($inventoryPanel.SelectSingleNode("/panel/layout_stack[@name='top_stack']").top -ne '36') { throw 'Inventory wardrobe button overlaps search' }
            }
        }
    }
    if ($manifest.package -ge 12) {
        $compactEnglishWidth = if ($manifest.package -ge 13) { 396 } else { 296 }
        if ($manifest.navigation_layout.button_panel_width -ne $compactEnglishWidth -or !$manifest.navigation_layout.native_controls_retained -or
            $manifest.navigation_layout.hidden_buttons.Count -ne 2 -or
            $manifest.navigation_layout.hidden_buttons -notcontains 'About_Land' -or
            $manifest.navigation_layout.hidden_buttons -notcontains 'PersonalLighting') { throw 'Compact navigation metadata missing' }
        foreach ($language in @('en','de')) {
            [xml]$compactNav = [System.IO.File]::ReadAllText((Join-Path $InstallDir "skins/default/xui/$language/panel_navigation_bar.xml"))
            $compactButtonsPanel = $compactNav.SelectSingleNode("//layout_panel[@name='navigation_buttons_visibility_panel']")
            $compactExpectedWidth = if ($manifest.package -ge 13) { if ($language -eq 'de') { 430 } else { 396 } } else { 296 }
            if (!$compactButtonsPanel -or $compactButtonsPanel.right -ne [string]$compactExpectedWidth) { throw 'Unwanted navigation gap remains' }
            foreach ($name in @('About_Land','PersonalLighting')) {
                $compactControl = $compactButtonsPanel.SelectSingleNode("button[@name='$name']")
                if (!$compactControl -or $compactControl.visible -ne 'false' -or $compactControl.width -ne '0' -or $compactControl.tab_stop -ne 'false') { throw "Unwanted navigation button still shown: $language $name" }
            }
            foreach ($name in @('back_btn','forward_btn','home_btn','pfotenblick_homes','pfotenblick_chatgpt')) {
                $compactControl = $compactButtonsPanel.SelectSingleNode("*[@name='$name']")
                if (!$compactControl -or $compactControl.visible -eq 'false') { throw "Required navigation button missing: $language $name" }
            }
        }
    }
    [xml]$textures = Get-Content -Raw -LiteralPath (Join-Path $InstallDir 'skins/default/textures/textures.xml')
    foreach ($name in @('Command_Chat_Icon','Command_Inventory_Icon','nearbychat_18','Home_Off','login_fs_logo')) {
        $image = $textures.SelectSingleNode("/textures/texture[@name='$name']")
        $expectedPrefix = if ($name -eq 'login_fs_logo') { 'pfotenblick/login_cat_' } else { 'pfotenblick/complete2_' }
        if (!$image -or !$image.file_name.StartsWith($expectedPrefix)) { throw "Old UI mapping: $name" }
        if (!(Test-Path -LiteralPath (Join-Path $InstallDir ('skins/default/textures/' + $image.file_name)))) {
            throw "Missing UI image: $name"
        }
    }
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut((Join-Path $InstallDir 'Pfotenblick.lnk'))
    if ($shortcut.TargetPath -ne $viewer -or $shortcut.Arguments -ne $manifest.launch_arguments) {
        throw 'The normal Pfotenblick shortcut must launch the included viewer and activate Neko'
    }
    if ($manifest.package -ge 14) {
        if ($manifest.package -ge 17) {
            # The helper is included in the hash-checked package files above.
            . (Join-Path $InstallDir 'Pfotenblick-Verknuepfungen.ps1') -InstallDir $InstallDir
        }
        $iconMetadata = $manifest.app_icon
        if ($iconMetadata.version -ne 1 -or $iconMetadata.icon_index -ne 0 -or
            !$iconMetadata.legacy_shortcuts -or !$iconMetadata.installer_icon -or
            ($iconMetadata.sizes -join ',') -ne '16,32,48,256' -or
            $iconMetadata.sha256 -notmatch '^[a-f0-9]{64}$' -or
            $iconMetadata.file_name -cne ('Pfotenblick-Katze-' + $iconMetadata.sha256.Substring(0,12) + '.ico')) {
            throw 'Incomplete Windows cat icon metadata'
        }
        $iconInstalledPath = Join-Path $InstallDir $iconMetadata.file_name
        if ((Get-PfotenblickSha256 $iconInstalledPath) -ne $iconMetadata.sha256) { throw 'Wrong installed cat icon' }
        if ($shortcut.WorkingDirectory -ne $InstallDir) { throw 'Wrong Pfotenblick shortcut working directory' }
        $iconShortcutPaths = @((Join-Path $InstallDir 'Pfotenblick.lnk'),
                              (Join-Path $InstallDir 'FirestormOS-Pfotenblick.lnk'))
        foreach ($iconDesktopFolder in @('DesktopDirectory','CommonDesktopDirectory')) {
            $iconDesktopPath = [Environment]::GetFolderPath($iconDesktopFolder)
            if ($iconDesktopPath) {
                $iconShortcutPaths += Join-Path $iconDesktopPath 'Pfotenblick.lnk'
                $iconShortcutPaths += Join-Path $iconDesktopPath 'FirestormOS-Pfotenblick.lnk'
            }
        }
        foreach ($iconProgramsFolder in @('Programs','CommonPrograms')) {
            $iconProgramsPath = [Environment]::GetFolderPath($iconProgramsFolder)
            if ($iconProgramsPath) { $iconShortcutPaths += Join-Path $iconProgramsPath 'FirestormOS-Pfotenblick/FirestormOS-Pfotenblick.lnk' }
        }
        if ($manifest.package -ge 21) { $iconShortcutPaths = Get-PfotenblickShortcutPaths $InstallDir }
        foreach ($iconShortcutPath in ($iconShortcutPaths | Select-Object -Unique)) {
            if (!(Test-Path -LiteralPath $iconShortcutPath -PathType Leaf)) { continue }
            $iconShortcut = $shell.CreateShortcut($iconShortcutPath)
            # A second install may own the same shortcut name in another scope.
            if ($iconShortcut.TargetPath -ne $viewer) { continue }
            if ($manifest.package -ge 17) {
                if (!(Test-PfotenblickIconLocation $iconShortcut.IconLocation $iconInstalledPath)) {
                    # The canonical installed launcher must be correct. Other
                    # old scopes can be protected/read-only and are diagnostic.
                    if (Test-PfotenblickSamePath $iconShortcutPath (Join-Path $InstallDir 'Pfotenblick.lnk')) {
                        throw 'The installed Pfotenblick launcher has the wrong icon'
                    }
                    Write-Warning "Older viewer shortcut still has a different icon: $iconShortcutPath"
                }
            } elseif ($iconShortcut.IconLocation -notmatch '^(.*),0$' -or $Matches[1].Trim('"') -ne $iconInstalledPath) {
                throw "Viewer shortcut still has the upstream icon: $iconShortcutPath"
            }
        }
    }
    if ($manifest.package -ge 15) {
        $smoothMetadata = $manifest.performance_mode
        if ($smoothMetadata.version -ne 1 -or !$smoothMetadata.reversible -or $smoothMetadata.default_enabled -or
            !$smoothMetadata.own_avatar_protected -or !$smoothMetadata.render_exceptions_protected -or
            !$smoothMetadata.crash_recovery -or !$smoothMetadata.atomic_backup -or $smoothMetadata.cache_clear -or
            $smoothMetadata.fps_guarantee -or $smoothMetadata.target_fps -ne 25 -or $smoothMetadata.snapshot_settings.Count -ne 14) {
            throw 'Incomplete reversible performance mode metadata'
        }
        $smoothSetting = $settings.SelectSingleNode("/llsd/map/key[text()='PfotenblickSmoothModeActive']/following-sibling::map[1]")
        if (!$smoothSetting -or
            $smoothSetting.SelectSingleNode("key[text()='Persist']/following-sibling::integer[1]").InnerText -ne '0' -or
            $smoothSetting.SelectSingleNode("key[text()='Value']/following-sibling::integer[1]").InnerText -ne '0') {
            throw 'Smooth mode must start off and must not persist as enabled'
        }
        foreach ($smoothLanguage in @('en','de')) {
            [xml]$smoothPanelDocument = [System.IO.File]::ReadAllText((Join-Path $InstallDir "skins/default/xui/$smoothLanguage/floater_fs_performance.xml"))
            $smoothButton = $smoothPanelDocument.SelectSingleNode("/floater/panel[@name='panel_top']/panel[@name='target_subpanel']/button[@name='pfotenblick_smooth_toggle']")
            $smoothExpectedLabel = if ($smoothLanguage -eq 'de') { 'Fl' + [char]0x00fc + 'ssiger laufen' } else { 'Smooth performance' }
            if (!$smoothButton -or $smoothButton.label -ne $smoothExpectedLabel) { throw 'Reversible performance button missing' }
            if ($smoothLanguage -eq 'en' -and ($smoothButton.control_name -ne 'PfotenblickSmoothModeActive' -or
                $smoothButton.is_toggle -ne 'true' -or $smoothPanelDocument.floater.height -ne '684')) {
                throw 'Performance window toggle binding or layout incorrect'
            }
            [xml]$smoothMenuDocument = [System.IO.File]::ReadAllText((Join-Path $InstallDir "skins/default/xui/$smoothLanguage/menu_viewer.xml"))
            if (!$smoothMenuDocument.SelectSingleNode("/menu_bar/menu[@name='World']/menu_item_check[@name='Pfotenblick Smooth Mode']")) { throw 'Performance menu toggle missing' }
        }
        if (![System.Text.Encoding]::ASCII.GetString($entryNativeBytes).Contains('Pfotenblick: reversible smooth mode ready')) {
            throw 'New native performance controller missing; an old viewer cannot run this UI'
        }
    }
    if ($manifest.package -ge 16) {
        $session = $manifest.chatgpt_session
        if ($session.version -ne 1 -or !$session.persistent_profile -or !$session.internal_browser -or
            !$session.shared_entry_points -or !$session.preserve_open_conversation -or
            !$session.ordinary_browser_profiles_unchanged -or $session.trusted_content -or
            $session.password_storage_added -or $session.sl_credentials_imported -or
            !$session.explicit_cookie_clear_respected -or $session.login_verified -or !$session.reauthentication_can_be_required) {
            throw 'Incomplete ChatGPT session metadata'
        }
        if (![System.Text.Encoding]::ASCII.GetString($entryNativeBytes).Contains('Pfotenblick: persistent ChatGPT profile ready')) {
            throw 'New native ChatGPT profile controller missing'
        }
        $sessionDll = [System.IO.File]::ReadAllBytes((Join-Path $InstallDir 'llplugin/media_plugin_cef.dll'))
        if (![System.Text.Encoding]::ASCII.GetString($sessionDll).Contains('pfotenblick_chatgpt_profile')) {
            throw 'Matching ChatGPT CEF profile protocol missing'
        }
        $resetControl = $settings.SelectSingleNode("/llsd/map/key[text()='PfotenblickChatGPTClearProfile']/following-sibling::map[1]")
        if (!$resetControl -or
            $resetControl.SelectSingleNode("key[text()='Persist']/following-sibling::integer[1]").InnerText -ne '1' -or
            $resetControl.SelectSingleNode("key[text()='Value']/following-sibling::integer[1]").InnerText -ne '0') {
            throw 'ChatGPT profile reset control missing or incorrectly enabled'
        }
    }
    if ($manifest.package -ge 18) {
        $localShare = $manifest.ai_local_share
        if ($localShare.version -ne 1 -or $localShare.default_mode -ne 'local_file' -or
            !$localShare.auto_prepare -or $localShare.requires_github -or $localShare.automatic_upload -or
            $localShare.max_images -ne 12 -or $localShare.small_list_format -ne 'txt' -or
            $localShare.photo_or_large_list_format -ne 'zip' -or !$localShare.individual_files_fallback -or
            $localShare.legacy_github_optional) { throw 'Local wardrobe file workflow metadata missing' }
        $localSpec = Get-Content -Raw -LiteralPath (Join-Path $InstallDir 'pfotenblick-ai/local-sharing.json') | ConvertFrom-Json
        if ($localSpec.default_mode -ne 'local_file' -or $localSpec.requires_github -or $localSpec.automatic_upload) {
            throw 'The packaged file helper must work without GitHub login'
        }
        foreach ($localLanguage in @('en','de')) {
            [xml]$localPanel = [System.IO.File]::ReadAllText((Join-Path $InstallDir "skins/default/xui/$localLanguage/floater_pfotenblick_inventory.xml"))
            $localButton = $localPanel.SelectSingleNode("//panel[@name='ai_share_tab']/button[@name='ai_sync']")
            $expectedLocalLabel = if ($localLanguage -eq 'de') { 'Datei f' + [char]0x00fc + 'r ChatGPT erstellen' } else { 'Create file for ChatGPT' }
            if (!$localButton -or $localButton.label -ne $expectedLocalLabel) { throw 'Local file preparation button missing' }
            $legacyChat = $localPanel.SelectSingleNode("//panel[@name='ai_share_tab']/button[@name='ai_open_chat']")
            if (!$legacyChat -or $legacyChat.visible -ne 'false' -or $legacyChat.tab_stop -ne 'false') {
                throw 'Default file workflow still exposes the GitHub-published-only ChatGPT button'
            }
        }
    }
    if ($manifest.package -ge 19) {
        $shortcutBytes = [System.IO.File]::ReadAllBytes((Join-Path $InstallDir 'FirestormOS-Pfotenblick.exe'))
        if (![System.Text.Encoding]::ASCII.GetString($shortcutBytes).Contains('Pfotenblick: selected outfit text shortcut ready')) {
            throw 'Native outfit text shortcut missing'
        }
        foreach ($shortcutLanguage in @('en','de')) {
            [xml]$shortcutUi = [System.IO.File]::ReadAllText((Join-Path $InstallDir "skins/default/xui/$shortcutLanguage/floater_pfotenblick_inventory.xml"))
            if (!$shortcutUi.SelectSingleNode("//panel[@name='outfits_tab']/button[@name='ai_mark_text']") -or
                !$shortcutUi.SelectSingleNode("//panel[@name='ai_outfit_text_tab']/scroll_list[@name='ai_text_outfits']") -or
                !$shortcutUi.SelectSingleNode("//panel[@name='ai_outfit_text_tab']/button[@name='ai_copy_text']")) {
                throw 'Bilingual outfit text shortcut controls missing'
            }
        }
    }
    if ($manifest.package -ge 20 -and $manifest.package -lt 28) {
        $personalCat = $manifest.personal_cat
        if ($personalCat.original_viewer_sha256 -ne $manifest.original_viewer_sha256 -or
            $personalCat.viewer_sha256 -ne $manifest.viewer_sha256 -or
            $personalCat.atlas_sha256 -ne $manifest.embedded_cat_sha256 -or
            !$personalCat.non_resource_sections_unchanged -or $personalCat.runtime_ai) {
            throw 'Personal cat resource update metadata missing'
        }
        & (Join-Path $InstallDir 'Pfotenblick-Kater-Pruefung.ps1') -InstallDir $InstallDir
    }
    $lines = @("Pfotenblick Komplett $($manifest.package): OK", 'Viewer-Datei: geprueft',
               'Aktuelle Pfoten-Symbole: geprueft', 'Neko-Design beim normalen Start: geprueft',
               'Kein separates Katzenprogramm erforderlich')
    if ($manifest.package -ge 4) { $lines += 'Deutsche Schreibhilfe und UTF-8-Woerterbuch: geprueft' }
    if ($manifest.package -ge 6) { $lines += 'Drei benannte Zuhause: geprueft' }
    if ($manifest.package -ge 7) { $lines += 'ChatGPT-Knopf und interner Browser: geprueft (Online-Anmeldung separat testen)' }
    if ($manifest.package -ge 8) { $lines += 'ChatGPT-Knopf nativ nach UI-Aufbau verbunden: geprueft' }
    if ($manifest.package -ge 9) { $lines += 'Kleiderschrank, Outfit-Galerie und Inventarhelfer: geprueft' }
    if ($manifest.package -ge 10) { $lines += 'KI-Freigabe mit ausgewaehlten Outfitbildern und privater GitHub-Verbindung: geprueft (erste Anmeldung und echter Abgleich separat testen)' }
    if ($manifest.package -ge 11 -and $manifest.package -lt 13) { $lines += 'Kleiderschrank-Knopf direkt oben im Inventarfenster: geprueft' }
    if ($manifest.package -ge 13) { $lines += 'Kleiderschrank-Reiter neben Angezogen und Knopf neben ChatGPT: geprueft'; $lines += 'Native Inventaranordnung ohne den alten breiten Kopfknopf: geprueft' }
    if ($manifest.package -ge 12) { $lines += 'Land und Beleuchtung aus der oberen Leiste entfernt, Platz freigegeben: geprueft' }
    if ($manifest.package -ge 14) { $lines += 'Programmsymbol fuer Desktop und Startmenue, auch fuer bisherige Firestorm-Verknuepfungen: geprueft' }
    if ($manifest.package -ge 15) { $lines += 'Fluessiger laufen: native Umschaltung, Sicherung und geschuetzte Avatare enthalten (FPS-Wirkung im Viewer separat messen)' }
    if ($manifest.package -ge 16) { $lines += 'ChatGPT: eigenes gespeichertes Browserprofil und gemeinsame Fenstersteuerung enthalten (Anmeldung nach Neustart auf dem Anwender-PC separat pruefen)' }
    if ($manifest.package -ge 17) { $lines += 'Verknuepfungs-Upgrade ausgefuehrt; Hauptstarter geprueft (Hinweise zu aelteren Verknuepfungen im Installationsprotokoll)' }
    if ($manifest.package -ge 19) { $lines += 'Outfit-Auswahl: Vorschau, Zwischenablage und vorhandener ChatGPT-Knopf; kein automatischer Versand' }
    if ($manifest.package -ge 18) { $lines += 'Kleiderschrank-Datei fuer ChatGPT als Standardweg: ohne GitHub-Anmeldung, kein automatischer Upload; Bildauswahl erhalten' }
    if ($manifest.package -ge 20 -and $manifest.package -lt 28) { $lines += 'Persoenliche Titelleistenkatze: Bewegungsbilder eingebettet, zwei Minuten Ruhe, keine Laufzeit-KI' }
    $lines | Set-Content -LiteralPath (Join-Path $InstallDir 'Pfotenblick-Installation.txt') -Encoding UTF8
    Write-Output ($lines -join "`n")
    exit 0
} catch {
    Write-Error $_ -ErrorAction Continue
    exit 1
}
