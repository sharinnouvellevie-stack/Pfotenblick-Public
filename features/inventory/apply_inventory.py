"""Integrate the native wardrobe using the viewer's existing inventory actions."""
from pathlib import Path
import shutil
import sys
import xml.etree.ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from source_integration import ensure_cmake_entries

FLOATER = 'pfotenblick_inventory'
MENU = 'Pfotenblick Wardrobe'
NATIVE_MARKER = b'Pfotenblick: wardrobe and inventory helper ready'
NATIVE_FILES = ('pfotenblickinventory.cpp', 'pfotenblickinventory.h', 'duplicate_images.h')


def replace_once(path, before, after):
    text = path.read_text(encoding='utf-8')
    if after in text:
        return
    if text.count(before) != 1:
        raise ValueError(f'Inventory integration anchor missing or ambiguous: {path}: {before!r}')
    path.write_text(text.replace(before, after), encoding='utf-8')


def stage_ui(source, output):
    here = Path(__file__).resolve().parent
    for lang in ('en', 'de'):
        relative = f'skins/default/xui/{lang}'
        target = output / relative
        target.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(here / f'floater_pfotenblick_inventory_{lang}.xml', target / 'floater_pfotenblick_inventory.xml')
        # Adapt the existing gallery layout, retaining all strings/controls its
        # native outfit observer and image handling expect.
        gallery_file = source / 'skins/default/xui/en/panel_outfit_gallery.xml'
        tree = ET.parse(gallery_file)
        root = tree.getroot()
        if lang == 'de':
            # Translation files only override labels; they are not complete
            # panels. Merge matching text/tooltip overrides into the base.
            localized = ET.parse(source / relative / 'panel_outfit_gallery.xml').getroot()
            for override in localized.iter():
                name = override.get('name')
                if not name or override is localized:
                    continue
                for node in root.iter(override.tag):
                    if node.get('name') == name:
                        if override.text and override.text.strip(): node.text = override.text
                        for attribute in ('tool_tip', 'label'):
                            if override.get(attribute): node.set(attribute, override.get(attribute))
        root.attrib.update(name='outfits_gallery', width='824', height='390')
        scroll = root.find("scroll_container[@name='gallery_scroll_panel']")
        if scroll is None:
            raise ValueError('Outfit gallery scroll panel missing')
        scroll.attrib.update(left='3', top='0', right='-3', height='352')
        bottom = root.find("panel[@name='bottom_panel']")
        if bottom is None:
            raise ValueError('Outfit gallery footer missing')
        bottom.attrib.update(left='4', top='357', width='816', follows='left|right|bottom')
        icon = bottom.find("icon[@name='dummy_icon']")
        if icon is not None:
            icon.attrib.update(width='816')
        tree.write(target / 'panel_pfotenblick_outfit_gallery.xml', encoding='utf-8', xml_declaration=True)
        path = target / 'menu_viewer.xml'
        original = path if path.exists() else source / relative / 'menu_viewer.xml'
        tree = ET.parse(original)
        menu = tree.getroot().find("menu[@name='Me']")
        if menu is None:
            raise ValueError('Avatar menu missing')
        for item in menu.findall(f"menu_item_call[@name='{MENU}']"):
            menu.remove(item)
        anchor = menu.find("menu_item_check[@name='Inventory']")
        if anchor is None:
            raise ValueError('Inventory menu entry missing')
        entry = ET.Element('menu_item_call', name=MENU, label='Kleiderschrank & Inventar …' if lang == 'de' else 'Wardrobe & inventory ...')
        ET.SubElement(entry, 'menu_item_call.on_click', function='Floater.ToggleOrBringToFront', parameter=FLOATER)
        ET.SubElement(entry, 'menu_item_call.on_enable', function='RLV.EnableIfNot', parameter='showinv')
        menu.insert(list(menu).index(anchor) + 1, entry)
        tree.write(path, encoding='utf-8', xml_declaration=True)


def apply(source):
    target = source / 'indra/newview'
    here = Path(__file__).resolve().parent
    for name in NATIVE_FILES:
        shutil.copyfile(here / name, target / name)
    ensure_cmake_entries(target/'CMakeLists.txt','    pfotenblickhomes.cpp',('pfotenblickinventory.cpp',))
    ensure_cmake_entries(target/'CMakeLists.txt','    pfotenblickhomes.h',('pfotenblickinventory.h','duplicate_images.h'))
    registry = target / 'llviewerfloaterreg.cpp'
    replace_once(registry, '#include "pfotenblickhomes.h"', '#include "pfotenblickhomes.h"\n#include "pfotenblickinventory.h"')
    anchor = '    LLFloaterReg::add("pfotenblick_homes", "floater_pfotenblick_homes.xml", &LLFloaterReg::build<PfotenblickHomes>);'
    replace_once(registry, anchor, anchor + '\n    LLFloaterReg::add("pfotenblick_inventory", "floater_pfotenblick_inventory.xml", &LLFloaterReg::build<PfotenblickInventory>);')
    stage_ui(target, target)
    print('Native wardrobe integrated: outfit gallery, clothes, duplicate images and five upload destinations.')
