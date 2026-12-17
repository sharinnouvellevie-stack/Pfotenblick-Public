"""Prepare a complete installer from the verified, already compiled viewer.

The base already contains the in-process cat. Its complete payload is repackaged
using the pinned upstream installer, with Neko active on the normal shortcut and
current artwork in both the base skin and theme. No runtime helper is installed.
"""
import argparse
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image

BASE_RUN = 44570320409
BASE_ZIP_SHA256 = "19b4a2276e6e6b52b4380f26ca70e28c305796887ef98adda7633db31603c3e9"
BASE_SETUP_SHA256 = "f67baf29af153aeebdf03276ee2a16e7a9afab16d72714a0401b75eec3aea7de"
VIEWER_SHA256 = "e5e725c0acba2a668deac7b4dc3ea3ff8046e070db492ba735e5ba002bb1172f"
VIEWER = "FirestormOS-Pfotenblick.exe"
CHANNEL = "Firestorm-Pfotenblick Komplett 2"
LAUNCH_ARGS = ('--set SkinCurrent firestorm --set SkinCurrentTheme pfotenblick_neko '
               '--channel "' + CHANNEL + '"')
IMAGES = {
    "Command_Chat_Icon": ("toolbar_icons/chat.png", "chat"),
    "nearbychat_18": ("toolbar_icons/nearbychat.png", "nearbychat"),
    "Command_Inventory_Icon": ("toolbar_icons/inventory.png", "inventory"),
    "Snapshot_Inventory": ("toolbar_icons/inventory.png", "inventory"),
    "Home_Off": ("navbar/Home_Off.png", "home"),
    "login_fs_logo": ("windows/login_fs_logo.png", "logo"),
}


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def checked_hash(path, expected):
    actual = sha256(path)
    if actual != expected:
        raise ValueError(f"Unexpected SHA-256 for {path.name}: {actual}")


def find_current_build(firestorm):
    """Select the staged installer and executable from one actual Release dir.

    The compiler emits firestorm-bin.exe, while viewer_manifest.py copies it to
    FirestormOS-Pfotenblick.exe in the package tree. Discover the directory
    first, then use literal child paths rather than shell-provider wildcards.
    Nested plugin installers are not candidates for the viewer installer.
    """
    releases = sorted(path for path in firestorm.glob("build-*/newview/Release")
                      if path.is_dir())
    if len(releases) != 1:
        raise ValueError(f"Expected one Release directory, found {len(releases)}: {releases}")
    release = releases[0]
    setups = sorted(path for path in release.glob("Phoenix-FirestormOS-Pfotenblick*_Setup.exe")
                    if path.is_file())
    viewer = release / VIEWER
    if len(setups) != 1 or not viewer.is_file():
        names = sorted(path.name for path in release.glob("*.exe"))
        raise ValueError(f"Incomplete native package in {release}: "
                         f"installers={len(setups)}, viewer_exists={viewer.is_file()}, "
                         f"executables={names}")
    return setups[0], viewer


def check_embedded_cat(viewer, seven_zip, expected_sprite):
    """Read the resource itself; 7-Zip's displayed paths vary by platform."""
    resource = subprocess.run(
        [str(seven_zip), "e", "-so", "-r", str(viewer), "60123"],
        check=True, capture_output=True).stdout
    if not resource.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("The base viewer has no readable embedded cat PNG")
    with Image.open(io.BytesIO(resource)) as actual, Image.open(expected_sprite) as expected:
        if actual.size != expected.size or actual.convert("RGBA").tobytes() != expected.convert("RGBA").tobytes():
            raise ValueError("The embedded cat does not match this source's sprite")
    return hashlib.sha256(resource).hexdigest()


def setting_value(root, name, value=None):
    children = list(root.find("map"))
    for index, child in enumerate(children[:-1]):
        if child.tag == "key" and child.text == name:
            values = list(children[index + 1])
            for pos, key in enumerate(values[:-1]):
                if key.tag == "key" and key.text == "Value":
                    if value is not None:
                        values[pos + 1].text = value
                    return values[pos + 1].text
    raise ValueError(f"Setting not found: {name}")


def write_xml(tree, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    tree.write(path, encoding="utf-8", xml_declaration=True)


def install_theme(repo, source, output, *, writing_assist=False):
    """Patch a staged package, preserving upstream settings and texture maps."""
    spec = importlib.util.spec_from_file_location("pfotenblick_theme", repo / "design/neko/create_theme.py")
    theme = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(theme)
    artwork = output.parent / "artwork"
    artwork.mkdir(parents=True, exist_ok=True)
    theme.build(artwork)
    generated = artwork / "pfotenblick_neko"
    texture_map = ET.parse(source / "skins/default/textures/textures.xml")
    names = {node.attrib.get("name"): node for node in texture_map.getroot()}
    mapping = ET.Element("textures", version="101")
    for name, (original, key) in IMAGES.items():
        if name not in names:
            raise ValueError(f"Upstream UI texture not found: {name}")
        # A new URL avoids loading cached UI pixels from older design updates.
        filename = f"pfotenblick/complete2_{key}.png"
        if key == "logo":
            digest = sha256(generated / "textures" / original)[:12]
            filename = f"pfotenblick/login_cat_{digest}.png"
        names[name].set("file_name", filename)
        ET.SubElement(mapping, "texture", name=name, file_name=filename,
                      preload="true" if name != "Snapshot_Inventory" else "false")
        for base in ("skins/default", "skins/firestorm",
                     "skins/firestorm/themes/pfotenblick_neko"):
            target = output / base / "textures"
            for relative in (original, filename):
                destination = target / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(generated / "textures" / original, destination)

    write_xml(texture_map, output / "skins/default/textures/textures.xml")
    # Register the same logical names at theme precedence as well.
    write_xml(ET.ElementTree(mapping), output / "skins/firestorm/themes/pfotenblick_neko/textures/textures.xml")
    shutil.copyfile(generated / "colors.xml", output / "skins/firestorm/themes/pfotenblick_neko/colors.xml")
    settings = ET.parse(source / "app_settings/settings.xml")
    setting_value(settings.getroot(), "SkinCurrent", "firestorm")
    setting_value(settings.getroot(), "SkinCurrentTheme", "pfotenblick_neko")
    writing = None
    if writing_assist:
        feature = repo / "features/writing-assist"
        if str(feature) not in sys.path:
            sys.path.insert(0, str(feature))
        spec = importlib.util.spec_from_file_location("pfotenblick_writing", feature / "prepare_writing.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        writing = module.prepare(source, output, feature, settings.getroot())
    write_xml(settings, output / "app_settings/settings.xml")
    return writing


def make_installer(source, output, repo, *, package_version=2,
                   launch_args=LAUNCH_ARGS):
    template_path = source / "indra/newview/installers/windows/installer_template.nsi"
    template = template_path.read_text(encoding="utf-8")
    if hashlib.sha256(template.encode("utf-8")).hexdigest() != "914a01e7f2d82c300fbf38bdec842fdd31d8764820116f443fae5af44c683e2e":
        raise ValueError("Unexpected upstream installer template")
    payload = output / "payload"
    shortcut_icon_args = ""
    if package_version >= 14:
        manifest = json.loads((payload / "pfotenblick-package.json").read_text(encoding="utf-8"))
        app_icon = manifest["app_icon"]
        icon_name = app_icon["file_name"]
        if not re.fullmatch(r"Pfotenblick-Katze-[a-f0-9]{12}\.ico", icon_name):
            raise ValueError("Unexpected Windows icon filename")
        checked_hash(payload / icon_name, app_icon["sha256"])
        # The viewer code stays exactly as compiled. Windows shortcuts and
        # NSIS use the separate, fingerprinted ICO instead of its upstream icon.
        for define in ("MUI_ICON", "MUI_UNICON"):
            template, count = re.subn(
                rf'^!define {define}\s+"[^"\n]+"$',
                lambda match: f'!define {define} "' + str(payload / icon_name).replace('/', '\\') + '"',
                template, flags=re.MULTILINE)
            if count != 1:
                raise ValueError(f"Expected one active {define} definition, found {count}")
        shortcut_icon_args = f' "$INSTDIR\\{icon_name}" 0'
        # Replace only the three active standard launcher lines, not the
        # commented upstream examples or the uninstall/protocol commands.
        template, count = re.subn(
            r'^(\s*"\$INSTDIR\\\$VIEWER_EXE" "\$SHORTCUT_LANG_PARAM")$',
            lambda match: match[1] + shortcut_icon_args,
            template, flags=re.MULTILINE)
        if count != 3:
            raise ValueError(f"Expected three standard viewer shortcuts, found {count}")
        registry_icon = 'WriteRegStr SHELL_CONTEXT "${MSUNINSTALL_KEY}" "DisplayIcon" '\
                        '\'"$INSTDIR\\$VIEWER_EXE"\''
        if template.count(registry_icon) != 1:
            raise ValueError("Installed-app icon registry anchor missing")
        template = template.replace(registry_icon,
                    'WriteRegStr SHELL_CONTEXT "${MSUNINSTALL_KEY}" "DisplayIcon" '\
                    f'\'"$INSTDIR\\{icon_name}",0\'')
    files = sorted(file for file in payload.rglob("*") if file.is_file())
    install, uninstall, directories = [], [], set()
    previous = None
    for file in files:
        relative = str(file.relative_to(payload)).replace("/", "\\")
        folder = str(file.parent.relative_to(payload)).replace("/", "\\")
        if folder == ".": folder = ""
        if previous != folder:
            install.append('SetOutPath "$INSTDIR' + ("\\" + folder if folder else "") + '"')
            previous = folder
        install.append('File "' + str(file).replace("/", "\\") + '"')
        uninstall.append('Delete "$INSTDIR\\' + relative + '"')
        for parent in file.relative_to(payload).parents:
            if str(parent) != ".": directories.add(str(parent).replace("/", "\\"))
    uninstall.extend('RMDir "$INSTDIR\\' + folder + '"'
                     for folder in sorted(directories, key=lambda name: (name.count("\\"), name), reverse=True))
    uninstall.extend(['Delete "$INSTDIR\\Pfotenblick.lnk"',
                      'Delete "$DESKTOP\\Pfotenblick.lnk"',
                      'Delete "$INSTDIR\\Pfotenblick-Schreibhilfe-Installation.txt"',
                      'Delete "$INSTDIR\\Pfotenblick-Installationspruefung.txt"',
                      'Delete "$INSTDIR\\Pfotenblick-Verknuepfungen-Installation.txt"',
                      'Delete "$INSTDIR\\Pfotenblick-Installation.txt"'])
    substitutions = {
        "%%VERSION%%": '\n'.join([
            '!define INSTEXE "' + VIEWER + '"', '!define VIEWER_EXE "' + VIEWER + '"',
            '!define VERSION "7.3.0"', '!define VERSION_LONG "7.3.0.82941"',
            '!define VERSION_DASHES "7-3-0-82941"', '!define VERSION_REGISTRY "7.3.0.82941(64)"']),
        "%%INST_VARS%%": '\n'.join([
            f'OutFile "Pfotenblick-Komplett-{package_version}-Setup.exe"', '!define INSTNAME "FirestormOS-Pfotenblick"',
            '!define SHORTCUT "Pfotenblick"', '!define DL_URL "https://github.com/sharinnouvellevie-stack/Pfotenblick-Public"',
            '!define URLNAME "secondlife"', '!define IS64BIT "1"', '!define ISAVX2 "0"',
            '!define ISOPENSIM "1"', '!define APPNAME "Pfotenblick"', '!define ICON_SUFFIX "_os"',
            f'Caption "Pfotenblick Komplett {package_version}"']),
        "%%SOURCE%%": str(source / "indra/newview").replace("/", "\\"),
        "%%PROGRAMFILES%%": '!define MULTIUSER_USE_PROGRAMFILES64',
        "%%ENGAGEREGISTRY%%": 'SetRegView 64',
        "%%INSTALL_FILES%%": '\n'.join(install), "%%DELETE_FILES%%": '\n'.join(uninstall),
    }
    for key, value in substitutions.items():
        if key not in template: raise ValueError(f"Missing installer anchor: {key}")
        template = template.replace(key, value)
    template = template.replace('!insertmacro MUI_PAGE_LICENSE "VivoxAUP.txt"',
                                '!insertmacro MUI_PAGE_LICENSE "' + str(payload / 'VivoxAUP.txt').replace('/', '\\') + '"')
    # This package includes the compatible build, so keep CPU compatibility
    # checks but don't offer the upstream project's unrelated AVX2 download.
    template = template.replace('Function CheckCPUFlagsAVX2_Prompt\n', 'Function CheckCPUFlagsAVX2_Prompt\n    Return ; Pfotenblick includes the compatible viewer\n')
    template = template.replace('$(CreateUrlRegistryEntries) IDNO', '$(CreateUrlRegistryEntries) /SD IDNO IDNO')
    nsis_args = launch_args.replace('"', '$\\"')
    original = 'StrCpy $SHORTCUT_LANG_PARAM "--set InstallLanguage $(LanguageCode)"'
    if original not in template: raise ValueError("Shortcut startup anchor missing")
    template = template.replace(original, 'StrCpy $SHORTCUT_LANG_PARAM "--set InstallLanguage $(LanguageCode) ' + nsis_args + '"')
    hook = (repo / "native/titlebar-cat/complete_setup.nsi").read_text(encoding="utf-8")
    writing_hook = ''
    if package_version >= 4:
        writing_hook = '\n'.join([
            'InitPluginsDir', 'SetOutPath "$PLUGINSDIR"',
            'File "' + str(output / 'initialize_writing.ps1').replace('/', '\\') + '"',
            "nsExec::ExecToStack /TIMEOUT=120000 '$\\\"$SYSDIR\\WindowsPowerShell\\v1.0\\powershell.exe$\\\" -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $\\\"$PLUGINSDIR\\initialize_writing.ps1$\\\" -InstallDir $\\\"$INSTDIR$\\\"'",
            'Pop $0', 'Pop $1',
            'FileOpen $2 "$INSTDIR\\Pfotenblick-Schreibhilfe-Installation.txt" w',
            'FileWrite $2 "$1$\\r$\\n"', 'FileClose $2', 'DetailPrint "$1"',
            '${If} $0 != 0', '  SetErrorLevel 1',
            '  MessageBox MB_ICONSTOP "Die Schreibhilfe konnte nicht eingerichtet werden. Details: Pfotenblick-Schreibhilfe-Installation.txt im Installationsordner." /SD IDOK',
            '  Abort', '${EndIf}'])
    hook = hook.replace('@WRITING_INIT@', writing_hook)
    repair_hook = ''
    if package_version >= 17:
        repair_hook = '\n'.join([
            'File "' + str(repo / 'features/windows-icon/repair_shortcuts.ps1').replace('/', '\\') + '"',
            'DetailPrint "Vorhandene Pfotenblick-Verknuepfungen aktualisieren..."',
            "nsExec::ExecToStack /TIMEOUT=120000 '$\\\"$SYSDIR\\WindowsPowerShell\\v1.0\\powershell.exe$\\\" -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $\\\"$PLUGINSDIR\\repair_shortcuts.ps1$\\\" -InstallDir $\\\"$INSTDIR$\\\"'",
            'Pop $0', 'Pop $1',
            'FileOpen $2 "$INSTDIR\\Pfotenblick-Verknuepfungen-Installation.txt" w',
            'FileWrite $2 "$1$\\r$\\n"', 'FileClose $2', 'DetailPrint "$1"',
            '${If} $0 != 0', '  SetErrorLevel 1',
            '  MessageBox MB_ICONSTOP "Die Pfotenblick-Startverknuepfung konnte nicht eingerichtet werden. Details stehen in Pfotenblick-Verknuepfungen-Installation.txt." /SD IDOK',
            '  Abort', '${EndIf}'])
    hook = hook.replace('@SHORTCUT_REPAIR@', repair_hook)
    hook = hook.replace('@SHORTCUT_ICON_ARGS@', shortcut_icon_args)
    hook = hook.replace("@PACKAGE_ROOT@", str(output).replace("/", "\\"))
    hook = hook.replace("@LAUNCH_ARGS@", nsis_args)
    anchor = 'REMOVE_SLV2_DONE:\n\nSectionEnd'
    if anchor not in template: raise ValueError("Installer completion anchor missing")
    template = template.replace(anchor, 'REMOVE_SLV2_DONE:\n\n' + hook + '\nSectionEnd')
    # Keep upstream LZMA so the saved native build and the complete delivery fit
    # the included artifact storage while this recovery is being verified.
    (output / "complete_setup.nsi").write_text(template, encoding="utf-8-sig")
    # Run the exact installer hook against the prepared real payload before
    # spending time compressing the full installer. This also exercises the
    # PowerShell child process in NSIS's environment, rather than only in CI.
    probe = '\n'.join([
        'Unicode true', '!include "LogicLib.nsh"',
        'Name "Pfotenblick installation verification probe"',
        'OutFile "Pfotenblick-Installationspruefung-Probe.exe"',
        *(['Icon "' + str(payload / icon_name).replace('/', '\\') + '"'] if package_version >= 14 else []),
        'RequestExecutionLevel admin', 'SilentInstall silent',
        'Var VIEWER_EXE', 'Section',
        'StrCpy $INSTDIR "' + str(payload).replace('/', '\\') + '"',
        'StrCpy $VIEWER_EXE "' + VIEWER + '"', hook, 'SectionEnd', ''])
    (output / "probe_setup.nsi").write_text(probe, encoding="utf-8-sig")


def prepare(base_zip, seven_zip, output, firestorm, *, native_setup=False,
            expected_setup_sha256=None, expected_viewer_sha256=None,
            base_run=None, source_head=None):
    if native_setup:
        for value in (expected_setup_sha256, expected_viewer_sha256):
            if not value or not re.fullmatch(r"[a-f0-9]{64}", value):
                raise ValueError("A fresh build requires both SHA-256 values")
        if not source_head or not re.fullmatch(r"[a-f0-9]{40}", source_head):
            raise ValueError("A fresh build requires its exact source commit")
        if not isinstance(base_run, int) or base_run <= 0:
            raise ValueError("A fresh build requires its workflow run ID")
        checked_hash(base_zip, expected_setup_sha256)
        setup_sha256 = expected_setup_sha256
        viewer_sha256 = expected_viewer_sha256
        package_version = 33
        launch_args = LAUNCH_ARGS.replace(CHANNEL, "Pfotenblick 33") + ' --set UsePieMenu 0 --settings settings_pfotenblick.xml'
    else:
        checked_hash(base_zip, BASE_ZIP_SHA256)
        setup_sha256 = BASE_SETUP_SHA256
        viewer_sha256 = VIEWER_SHA256
        package_version = 2
        base_run = BASE_RUN
        launch_args = LAUNCH_ARGS
    repo = Path(__file__).resolve().parents[2]
    output.mkdir(parents=True, exist_ok=True)
    base = output / "base-installer.exe"
    if native_setup:
        shutil.copyfile(base_zip, base)
    else:
        with zipfile.ZipFile(base_zip) as archive:
            candidates = [entry for entry in archive.infolist() if entry.filename.endswith("_Setup.exe")]
            if len(candidates) != 1:
                raise ValueError("Expected one complete base installer")
            with archive.open(candidates[0]) as src, base.open("wb") as dst:
                shutil.copyfileobj(src, dst)
    checked_hash(base, setup_sha256)
    source = output / "payload"
    if source.exists(): shutil.rmtree(source)
    subprocess.run([str(seven_zip), "x", "-y", "-o" + str(source), str(base)],
                   check=True, stdout=subprocess.DEVNULL)
    # NSIS's extraction-time plugins and the old uninstaller are not payload.
    for child in source.iterdir():
        if child.name.startswith("$"):
            if child.is_dir(): shutil.rmtree(child)
            else: child.unlink()
    (source / "uninst.exe").unlink(missing_ok=True)
    checked_hash(source / VIEWER, viewer_sha256)
    sprite_sha256 = check_embedded_cat(source / VIEWER, seven_zip,
                                      repo / "native/titlebar-cat/assets/cat.webp")
    if b"Pfotenblick: integrated title-bar cat attached" not in (source / VIEWER).read_bytes():
        raise ValueError("The base viewer has no built-in cat startup hook")
    catalog = ET.parse(source / "skins/skins.xml")
    if not any(item.text == "pfotenblick_neko" for item in catalog.iter("string")):
        raise ValueError("The base installer has no Neko theme catalog entry")

    overlay = output / "overlay"
    if overlay.exists(): shutil.rmtree(overlay)
    writing = install_theme(repo, source, overlay, writing_assist=package_version >= 4)
    if 22 <= package_version < 28:
        sys.path.insert(0, str(repo / 'features/loading-chase'))
        from loading_chase import stage as stage_loading_chase
        stage_loading_chase(repo, source, overlay)
    homes = None
    if package_version >= 6:
        feature = repo / "features/homes"
        if str(feature) not in sys.path:
            sys.path.insert(0, str(feature))
        from check_homes import stage as stage_homes
        homes = stage_homes(source, overlay)
    chatgpt_chat = None
    if package_version >= 7:
        feature = repo / "features/chatgpt-chat"
        if str(feature) not in sys.path:
            sys.path.insert(0, str(feature))
        from prepare_chat import stage as stage_chat
        chatgpt_chat = stage_chat(source, overlay)
    inventory = None
    if package_version >= 9:
        feature = repo / "features/inventory"
        if str(feature) not in sys.path:
            sys.path.insert(0, str(feature))
        from check_inventory import stage as stage_inventory
        inventory = stage_inventory(source, overlay)
    inventory_entry = None
    if package_version >= 11:
        feature = repo / "features/inventory-entry"
        if str(feature) not in sys.path:
            sys.path.insert(0, str(feature))
        from prepare_entry import stage as stage_entry
        inventory_entry = stage_entry(source, overlay)
        inventory["entry_point"] = "Inventory tab after Worn"
        inventory["entry_points"] = ["Inventory tab after Worn", "Navigation button beside ChatGPT", "Avatar menu"]
    ai_share = None
    if package_version >= 10:
        feature = repo / "features/ai-inventory"
        if str(feature) not in sys.path:
            sys.path.insert(0, str(feature))
        from apply_ai import stage as stage_ai
        ai_share = stage_ai(source, overlay, repo)
    navigation = None
    if package_version >= 12:
        feature = repo / "features/navigation-layout"
        if str(feature) not in sys.path:
            sys.path.insert(0, str(feature))
        from prepare_navigation import stage as stage_navigation
        navigation = stage_navigation(source, overlay)
    app_icon = None
    if package_version >= 14:
        feature = repo / "features/windows-icon"
        if str(feature) not in sys.path:
            sys.path.insert(0, str(feature))
        from prepare_icon import stage as stage_icon
        app_icon = stage_icon(repo, overlay)
    if package_version >= 17:
        shutil.copyfile(repo / 'features/windows-icon/repair_shortcuts.ps1', overlay / 'Pfotenblick-Verknuepfungen.ps1')
    performance_mode = None
    if package_version >= 15:
        feature = repo / "features/smooth-mode"
        if str(feature) not in sys.path:
            sys.path.insert(0, str(feature))
        from prepare_smooth import stage as stage_smooth
        performance_mode = stage_smooth(source, overlay)
    original_viewer_sha256 = viewer_sha256
    personal_cat = None
    if package_version >= 28:
        sys.path.insert(0, str(repo / 'features/personal-cat'))
        sys.path.insert(0, str(repo / 'features/modern'))
        from branding import windows_icon, rebrand
        app_icon = windows_icon(overlay, app_icon)
        viewer_sha256 = rebrand(source / VIEWER, original_viewer_sha256)
        sprite_sha256 = None
    elif package_version >= 20:
        feature = repo / 'features/personal-cat'
        sys.path.insert(0, str(feature))
        from resource_update import update_viewer
        personal_cat = update_viewer(source / VIEWER, original_viewer_sha256)
        personal_cat['original_cat_sha256'] = sprite_sha256
        viewer_sha256 = personal_cat['viewer_sha256']
        sprite_sha256 = check_embedded_cat(source / VIEWER, seven_zip, feature / 'atlas.png')
        cat_folder = overlay / 'pfotenblick-cat'
        cat_folder.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(feature / 'atlas.png', cat_folder / 'atlas.png')
        (cat_folder / 'personal-cat.json').write_text(json.dumps(personal_cat, indent=2), encoding='utf-8')
        shutil.copyfile(feature / 'check_installed.ps1', overlay / 'Pfotenblick-Kater-Pruefung.ps1')
    data = json.loads((source / "build_data.json").read_text())
    data["Pfotenblick Package"] = package_version
    data["Pfotenblick Base Run"] = base_run
    data["Pfotenblick Base Executable SHA256"] = original_viewer_sha256
    data["Pfotenblick Executable SHA256"] = viewer_sha256
    data["Pfotenblick Startup Arguments"] = launch_args
    if source_head:
        data["Pfotenblick Source Commit"] = source_head
    (overlay / "build_data.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    if package_version >= 25:
        sys.path.insert(0, str(repo / 'features/smartbar'))
        from prepare_smartbar import stage_bar
        stage_bar(source, overlay)
    if package_version >= 26:
        from prepare_menu import stage_menu
        stage_menu(source, overlay)
    if package_version >= 28:
        from modern import stage as stage_modern
        stage_modern(source, overlay)
    if package_version >= 29:
        from shell29 import stage29
        stage29(source, overlay)
    if package_version >= 30:
        if b"Pfotenblick 30 SmartPad native gallery" not in (source / VIEWER).read_bytes():
            raise ValueError("Missing version 30 gallery bindings")
        from shell30 import stage30
        stage30(source, overlay)
    files = {str(file.relative_to(overlay)).replace("\\", "/"): sha256(file)
             for file in sorted(overlay.rglob("*")) if file.is_file()}
    manifest = {"package": package_version, "viewer": VIEWER,
                "viewer_sha256": viewer_sha256, "setup_sha256": setup_sha256,
                "base_run": base_run, "source_head": source_head,
                "embedded_cat_sha256": sprite_sha256,
                "launch_arguments": launch_args, "files": files}
    if package_version >= 28:
        manifest['original_viewer_sha256'] = original_viewer_sha256
        manifest['design'] = 'violet-paw'
    if personal_cat:
        manifest['original_viewer_sha256'] = original_viewer_sha256
        manifest['personal_cat'] = personal_cat
    if writing:
        manifest["writing_assist"] = writing
    if homes:
        manifest["homes"] = homes
    if chatgpt_chat:
        manifest["chatgpt_chat"] = chatgpt_chat
    if inventory:
        manifest["inventory_helper"] = inventory
    if ai_share:
        manifest["ai_catalogue"] = ai_share
    if package_version >= 18:
        from prepare_local import check as check_local_share
        manifest["ai_local_share"] = check_local_share(overlay)
        manifest["ai_catalogue"]["optional"] = True
    if inventory_entry:
        manifest["inventory_entry"] = inventory_entry
        manifest["package_source_head"] = os.environ.get("GITHUB_SHA", source_head)
    if navigation:
        manifest["navigation_layout"] = navigation
    if app_icon:
        manifest["app_icon"] = app_icon
    if performance_mode:
        manifest["performance_mode"] = performance_mode
    if package_version >= 16:
        session_feature = repo / "features/chatgpt-chat"
        if str(session_feature) not in sys.path:
            sys.path.insert(0, str(session_feature))
        from prepare_session import check as check_chat_session
        # Both the new viewer and the matching CEF DLL are required.
        manifest["chatgpt_session"] = check_chat_session(source)
    (overlay / "pfotenblick-package.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    shutil.copytree(overlay, source, dirs_exist_ok=True)
    make_installer(firestorm, output, repo, package_version=package_version,
                   launch_args=launch_args)
    shutil.copyfile(repo / "native/titlebar-cat/verify_complete.ps1", output / "verify_complete.ps1")
    if writing:
        shutil.copyfile(repo / "features/writing-assist/initialize_writing.ps1", output / "initialize_writing.ps1")
        if package_version >= 29:
            init = output / "initialize_writing.ps1"
            code = init.read_text(encoding="utf-8-sig")
            layout = (repo / "features/modern/layout_profile.ps1").read_text(encoding="utf-8")
            anchor = 'Update-ManagedCorrections $feature $UserSettingsDir'
            assert code.count(anchor) == 2 and code.count('\ntry {\n') == 1
            code = code.replace('\ntry {\n', '\n' + layout + '\ntry {\n')
            code = code.replace(anchor, anchor + '\n    Install-PfotenblickLayout $UserSettingsDir')
            init.write_text(code, encoding="utf-8-sig")
    print(f"Verified complete base; prepared {len(files)} artwork/settings files")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base_zip", type=Path)
    parser.add_argument("--seven-zip", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--firestorm", type=Path, required=True)
    parser.add_argument("--native-setup", action="store_true",
                        help="Package the freshly compiled installer instead of the archived ZIP")
    parser.add_argument("--current-build", action="store_true",
                        help="Discover the freshly built Release package below the input source directory")
    parser.add_argument("--expected-setup-sha256")
    parser.add_argument("--expected-viewer-sha256")
    parser.add_argument("--base-run", type=int)
    parser.add_argument("--source-head")
    options = parser.parse_args()
    if options.current_build:
        options.base_zip, viewer = find_current_build(options.base_zip.resolve())
        options.native_setup = True
        options.expected_setup_sha256 = sha256(options.base_zip)
        options.expected_viewer_sha256 = sha256(viewer)
        print(f"Native installer: {options.base_zip}")
        print(f"Staged viewer: {viewer}")
    prepare(options.base_zip.resolve(), options.seven_zip.resolve(),
            options.output.resolve(), options.firestorm.resolve(),
            native_setup=options.native_setup,
            expected_setup_sha256=options.expected_setup_sha256,
            expected_viewer_sha256=options.expected_viewer_sha256,
            base_run=options.base_run, source_head=options.source_head)
