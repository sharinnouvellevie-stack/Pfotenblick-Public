"""Exercise compact navigation with the real homes and ChatGPT integration."""
from pathlib import Path
import argparse
import hashlib
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
from prepare_navigation import HIDDEN, check, stage

repo = Path(__file__).resolve().parents[2]
for name in ('homes', 'chatgpt-chat'):
    sys.path.insert(0, str(repo / 'features' / name))
from apply_homes import apply as apply_homes
from apply_chat import apply as apply_chat
from check_homes import check as check_homes
from prepare_chat import check as check_chat


def integration(source, output=None):
    with tempfile.TemporaryDirectory() as directory:
        fixture = Path(directory)
        target = fixture / 'indra/newview'
        files = ['CMakeLists.txt', 'llviewerfloaterreg.cpp', 'llnavigationbar.cpp',
                 'app_settings/settings_per_account.xml']
        files += [f'skins/default/xui/{language}/{name}.xml'
                  for language in ('en', 'de') for name in ('menu_viewer', 'panel_navigation_bar')]
        for name in files:
            destination = target / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / 'indra/newview' / name, destination)
        apply_homes(fixture)
        apply_chat(fixture)
        check_homes(target)
        check_chat(target, require_runtime=False)
        menus = [target / f'skins/default/xui/{language}/menu_viewer.xml' for language in ('en', 'de')]
        menu_hashes = [hashlib.sha256(path.read_bytes()).hexdigest() for path in menus]
        stage(target, target)
        assert menu_hashes == [hashlib.sha256(path.read_bytes()).hexdigest() for path in menus], 'Navigation cleanup changed a menu'
        nav_files = [target / f'skins/default/xui/{language}/panel_navigation_bar.xml' for language in ('en', 'de')]
        hashes = [hashlib.sha256(path.read_bytes()).hexdigest() for path in nav_files]
        for repetition in range(3):
            apply_homes(fixture)
            apply_chat(fixture)
            stage(target, target)
            check_homes(target)
            check_chat(target, require_runtime=False)
            check(target)
            assert hashes == [hashlib.sha256(path.read_bytes()).hexdigest() for path in nav_files], 'Repeated combined integration changed compact navigation'
        for path in nav_files:
            root = ET.parse(path).getroot()
            for name in HIDDEN:
                nodes = root.findall(f".//button[@name='{name}']")
                assert len(nodes) == 1 and nodes[0].get('visible') == 'false'
        if output is not None:
            for language, path in zip(('en', 'de'), nav_files):
                destination = output / f'skins/default/xui/{language}/panel_navigation_bar.xml'
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, destination)
        print('Compact navigation passed across four complete homes/ChatGPT/cleanup cycles: both unwanted buttons hidden, no reserved gap, native controls retained, other buttons and menus preserved.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    integration(args.source, args.output)
