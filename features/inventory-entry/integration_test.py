"""Verify native tab selection, the second entry and unchanged stock inventory layout."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
from apply_entry import BINDING, SAFE_ACTIVE, apply
from prepare_entry import TAB, BUTTON, MARKER, FLOATER, check, prepare_panel, stage

repo = Path(__file__).resolve().parents[2]
for feature in ('homes', 'chatgpt-chat', 'navigation-layout'):
    sys.path.insert(0, str(repo / 'features' / feature))
from apply_homes import apply as apply_homes
from apply_chat import apply as apply_chat
from check_homes import check as check_homes
from prepare_chat import check as check_chat
from prepare_navigation import stage as compact_navigation


def stock_layout(root):
    root = ET.fromstring(ET.tostring(root))
    tabs = root.find(".//tab_container[@name='inventory filter tabs']")
    for tab in tabs.findall(f"panel[@name='{TAB}']"):
        tabs.remove(tab)
    return ET.canonicalize(ET.tostring(root, encoding='unicode'))


def integration(source, output=None):
    with tempfile.TemporaryDirectory() as directory:
        fixture = Path(directory)
        target = fixture / 'indra/newview'
        names = ['CMakeLists.txt', 'llviewerfloaterreg.cpp', 'llnavigationbar.cpp',
                 'llpanelmaininventory.cpp', 'app_settings/settings_per_account.xml']
        names += [f'skins/default/xui/{lang}/{name}.xml' for lang in ('en', 'de')
                  for name in ('menu_viewer', 'panel_navigation_bar', 'panel_main_inventory')]
        for name in names:
            path = target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / 'indra/newview' / name, path)
        originals = {lang: stock_layout(ET.parse(target / f'skins/default/xui/{lang}/panel_main_inventory.xml').getroot())
                     for lang in ('en', 'de')}
        apply_homes(fixture)
        apply_chat(fixture)
        apply(fixture)
        stage(target, target, require_runtime=False)
        navigation = compact_navigation(target, target)
        paths = [target / 'llpanelmaininventory.cpp']
        paths += [target / f'skins/default/xui/{lang}/{name}.xml' for lang in ('en', 'de')
                  for name in ('panel_main_inventory', 'panel_navigation_bar')]
        hashes = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
        for repeat in range(3):
            apply_homes(fixture)
            apply_chat(fixture)
            apply(fixture)
            stage(target, target, require_runtime=False)
            compact_navigation(target, target)
            check_homes(target)
            check_chat(target, require_runtime=False)
            check(target)
            assert hashes == {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}, 'Combined tab/navigation integration is not stable'
        for lang in ('en', 'de'):
            root = ET.parse(target / f'skins/default/xui/{lang}/panel_main_inventory.xml').getroot()
            assert stock_layout(root) == originals[lang], 'An original inventory layout attribute or control changed'
            legacy = Path(__file__).resolve().parent / f'fixtures/package12_panel_main_inventory_{lang}.xml'
            migrated = prepare_panel(legacy.read_bytes(), lang)
            assert stock_layout(migrated) == originals[lang], 'The reported old header/gap layout was not completely restored'
        native = (target / 'llpanelmaininventory.cpp').read_text()
        assert native.count(BINDING) == 1 and MARKER.decode() in native
        assert native.count(SAFE_ACTIVE) == 1
        assert f'selected.asString() != "{TAB}"' in BINDING and f'showInstance("{FLOATER}")' in BINDING
        old = target / 'FirestormOS-Pfotenblick.exe'
        old.write_bytes(b'older viewer without the native inventory tab validation')
        try:
            try:
                stage(target, target)
            except ValueError as error:
                assert 'old viewer' in str(error)
            else:
                raise AssertionError('Old native viewer was accepted')
        finally:
            old.unlink()
        if output is not None:
            for lang in ('en', 'de'):
                for name in ('panel_main_inventory', 'panel_navigation_bar'):
                    src = target / f'skins/default/xui/{lang}/{name}.xml'
                    dst = output / src.relative_to(target)
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(src, dst)
            (output / 'entry-test-viewer.bin').write_bytes(MARKER)
            data = {'package': 13, 'package_source_head': '0' * 40, 'inventory_entry': check(target),
                    'navigation_layout': navigation}
            (output / 'pfotenblick-entry-test.json').write_text(json.dumps(data))
    generated = Path(__file__).resolve().parent / 'generated'
    generated.mkdir(exist_ok=True)
    ui = (source / 'indra/llui/llui.cpp').read_text()
    assert 'reg.add("Button.SetFloaterToggle", boost::bind(&LLButton::setFloaterToggle, _1, _2));' in ui
    button = (source / 'indra/llui/llbutton.cpp').read_text()
    callback = re.search(r'void LLButton::setFloaterToggle\(LLUICtrl\* ctrl, const LLSD& sdname\)\s*\{.*?\n\}', button, re.S)
    assert callback
    (generated / 'actual_binding.inc').write_text(callback.group(0) + '\n')
    (generated / 'target.inc').write_text(f'const char* TargetFloater = "{FLOATER}";\n')
    tabs = (source / 'indra/llui/lltabcontainer.cpp').read_text()
    selection = re.search(r'bool LLTabContainer::selectTab\(S32 which\)\s*\{.*?\n\}', tabs, re.S)
    assert selection and 'mValidateSignal' in selection.group(0)
    idle = (source / 'indra/llcommon/llcallbacklist.h').read_text()
    assert 'void doOnIdleOneTime(nullary_func_t callable);' in idle
    (generated / 'native_tab_binding.inc').write_text(
        'void bindNativeInventoryTab(LLTabContainer* mFilterTabs)\n{\n' + BINDING + '\n}\n' + selection.group(0) + '\n')
    print('Inventory tab and navbar entry passed across four integration cycles; tab follows Worn, navbar button follows ChatGPT, stock layout and old-header migration match every original control/attribute, old binaries rejected. Actual native selection and button callbacks exported for compile/click tests.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    integration(args.source, args.output)
