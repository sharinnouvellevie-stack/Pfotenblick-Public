"""Check real source composition, startup order, UI layout and old-build rejection."""
from pathlib import Path
import argparse
import hashlib
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
from apply_smooth import apply, PROTECTION
from prepare_smooth import ACTIVE, BUTTON, MENU, MARKER, SETTINGS, stage, check
from export_native import export

REPO = Path(__file__).resolve().parents[2]
for feature in ('homes', 'chatgpt-chat', 'inventory', 'ai-inventory', 'inventory-entry', 'navigation-layout'):
    sys.path.insert(0, str(REPO / 'features' / feature))
from apply_homes import apply as homes
from apply_chat import apply as chat
from apply_inventory import apply as wardrobe
from apply_ai import apply as ai, check as check_ai
from apply_entry import apply as entry
from prepare_navigation import stage as navigation
from check_homes import check as check_homes
from prepare_chat import check as check_chat
from check_inventory import check as check_inventory
from prepare_entry import check as check_entry, stage as stage_entry


def canonical(path, remove_ours=False):
    root = ET.parse(path).getroot()
    if remove_ours:
        for parent in root.iter():
            for child in list(parent):
                if child.get('name') in (BUTTON, MENU, 'pfotenblick_smooth_hint'):
                    parent.remove(child)
        if root.tag == 'floater' and root.get('height') == '684':
            root.set('height', '652')
            root.find("panel[@name='panel_top']").set('height', '600')
            root.find("panel[@name='panel_top']/panel[@name='target_subpanel']").set('height', '55')
            for panel in root.findall('panel'):
                if panel.get('name') != 'panel_top': panel.set('top', '115')
        if root.tag == 'llsd':
            mapping = root.find('map');children = list(mapping)
            for i, key in enumerate(children):
                if key.tag == 'key' and key.text == ACTIVE:
                    mapping.remove(key);mapping.remove(children[i + 1])
    return ET.canonicalize(ET.tostring(root, encoding='unicode'))


def integration(source, output=None):
    with tempfile.TemporaryDirectory() as temporary:
        fixture = Path(temporary)
        target = fixture / 'indra/newview'
        names = ['CMakeLists.txt', 'llviewerfloaterreg.cpp', 'llnavigationbar.cpp',
                 'llpanelmaininventory.cpp', 'llappviewer.cpp', 'llvoavatar.cpp',
                 'app_settings/settings.xml', 'app_settings/settings_per_account.xml']
        names += [f'skins/default/xui/{lang}/{name}.xml' for lang in ('en', 'de')
                  for name in ('menu_viewer', 'panel_navigation_bar', 'panel_main_inventory',
                               'panel_outfit_gallery', 'floater_fs_performance')]
        for name in names:
            path = target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / 'indra/newview' / name, path)
        # Compose all existing user-facing features before adding the toggle.
        homes(fixture); chat(fixture); wardrobe(fixture); ai(fixture); entry(fixture)
        stage_entry(target, target, require_runtime=False)
        navigation(target, target)
        xmls = [target / 'app_settings/settings.xml']
        xmls += [target / f'skins/default/xui/{lang}/{name}.xml' for lang in ('en', 'de')
                 for name in ('menu_viewer', 'floater_fs_performance')]
        originals = {path: canonical(path, True) for path in xmls}
        keep = [path for path in target.rglob('*') if path.is_file() and
                (path.name.startswith(('pfotenblickhomes.', 'pfotenblickinventory.', 'pfotenblickai.')) or
                 path.name in ('llnavigationbar.cpp', 'llpanelmaininventory.cpp',
                               'panel_main_inventory.xml', 'panel_navigation_bar.xml',
                               'floater_pfotenblick_inventory.xml'))]
        keep_hashes = {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in keep}
        apply(fixture)
        paths = xmls + [target / name for name in ('CMakeLists.txt', 'llappviewer.cpp', 'llvoavatar.cpp')]
        hashes = {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}
        for _ in range(3):
            apply(fixture)
            assert hashes == {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}, 'Repeated integration changed source'
        assert keep_hashes == {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in keep}, 'Existing wardrobe, homes, ChatGPT or AI implementation changed'
        for path in xmls:
            assert canonical(path, True) == originals[path], f'Original UI/default changed outside owned controls: {path.name}'
        check_homes(target); check_chat(target, require_runtime=False)
        check_inventory(target, require_runtime=False); check_ai(target, require_runtime=False); check_entry(target)
        app = (target / 'llappviewer.cpp').read_text(encoding='utf-8')
        assert app.index('pfotenblick::recoverSmoothMode();') < app.index('    settings_to_globals();')
        assert app.index('    initWindow();') < app.index('pfotenblick::initSmoothMode();')
        cleanup = app[app.index('bool LLAppViewer::cleanup()'):]
        assert cleanup.index('pfotenblick::shutdownSmoothMode();') < cleanup.index('gAgentAvatarp = NULL;')
        avatar_source = (target / 'llvoavatar.cpp').read_text()
        assert avatar_source.count(PROTECTION) == 1
        assert avatar_source.count('// Pfotenblick protects geometry AND shadows') == 1
        native = (target / 'pfotenblickperformance.cpp').read_text()
        assert 'Pfotenblick: reversible smooth mode ready' in native
        assert 'atomicSmoothFile' in native and 'std::filesystem::remove(journalPath(), error)' in native
        assert all('Cache' not in key for key in SETTINGS), 'Cache must not be part of the performance preset'
        header = (target / 'smooth_mode.h').read_text()
        assert all('"' + key + '"' in header for key in SETTINGS)
        before = {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in xmls}
        stage(target, target, require_runtime=False)
        assert before == {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in xmls}, 'Package stage and native integration differ'
        viewer = target / 'FirestormOS-Pfotenblick.exe'
        viewer.write_bytes(b'old verified viewer without reversible mode')
        try:
            stage(target, target)
        except ValueError as error:
            assert 'newly compiled viewer' in str(error)
        else:
            raise AssertionError('Old compiled base accepted for the new native feature')
        viewer.write_bytes(MARKER)
        metadata = check(target)
        if output:
            for path in xmls:
                destination = output / path.relative_to(target)
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, destination)
        print('Composition passed: four stable integrations, original controls/defaults preserved, wardrobe/ChatGPT/homes/AI unchanged, safe lifecycle, no cache settings, old binaries rejected.')
        print(metadata)
    export(source, Path(__file__).resolve().parent / 'generated')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    integration(args.source.resolve(), args.output)
