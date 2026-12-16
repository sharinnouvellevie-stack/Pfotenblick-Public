"""Place native wardrobe access after Worn and beside ChatGPT."""
from pathlib import Path
import argparse
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'chatgpt-chat'))
from prepare_chat import navigation_width

TAB = 'pfotenblick_wardrobe_tab'
BUTTON = 'pfotenblick_wardrobe_button'
CALLBACK = 'Button.SetFloaterToggle'
FLOATER = 'pfotenblick_inventory'
MARKER = b'Pfotenblick: native inventory wardrobe tab ready'
LABELS = {'en': 'Wardrobe', 'de': 'Kleiderschrank'}
WIDTHS = {'en': 94, 'de': 128}
TIPS = {'en': 'Open your wardrobe with outfits, clothes and AI sharing.',
        'de': 'Deinen Kleiderschrank mit Outfits, Kleidung und KI-Freigabe öffnen.'}


def prepare_panel(original, language):
    root = ET.fromstring(original)
    if root.get('name') != 'main inventory panel':
        raise ValueError('Unexpected native inventory panel')
    headers = root.findall(f"button[@name='{BUTTON}']")
    for header in headers:
        root.remove(header)
    if headers and language == 'en':
        # Restore the native layout, including saved/resized inventory windows.
        search = root.find("layout_stack[@name='top_stack']")
        search.attrib.pop('top', None)
        search.set('top_pad', '4')
        heights = {
            "panel[@name='default_inventory_panel']": '338',
            "panel[@name='default_inventory_panel']/tab_container": '338',
            "panel[@name='combination_view_inventory']": '338',
            "panel[@name='combination_view_inventory']/layout_stack": '338',
            ".//layout_panel[@name='comb_gallery_layout']": '228',
            ".//panel[@name='comb_gallery_view_inv']": '228',
        }
        for selector, height in heights.items():
            node = root.find(selector)
            if node is None:
                raise ValueError(f'Native inventory layout anchor missing: {selector}')
            node.set('height', height)
    tabs = root.find(".//tab_container[@name='inventory filter tabs']")
    if tabs is None:
        raise ValueError('Native inventory tabs missing')
    worn = tabs.find("worn_inventory_panel[@name='Worn Items']")
    if worn is None:
        raise ValueError('Worn inventory tab missing')
    for item in tabs.findall(f"panel[@name='{TAB}']"):
        tabs.remove(item)
    entry = ET.Element('panel', name=TAB, label=LABELS[language], tool_tip=TIPS[language])
    if language == 'en':
        entry.attrib.update(layout='topleft', follows='all', background_visible='false')
    tabs.insert(list(tabs).index(worn) + 1, entry)
    validate_panel(root, language)
    return root


def validate_panel(root, language):
    if root.find(f"button[@name='{BUTTON}']") is not None:
        raise ValueError('The obsolete inventory header must not return')
    tabs = root.find(".//tab_container[@name='inventory filter tabs']")
    if tabs is None:
        raise ValueError('Native inventory tabs missing')
    entries = tabs.findall(f"panel[@name='{TAB}']")
    worn = tabs.find("worn_inventory_panel[@name='Worn Items']")
    if len(entries) != 1 or worn is None or entries[0].get('label') != LABELS[language]:
        raise ValueError(f'Wardrobe inventory tab missing: {language}')
    if list(tabs).index(entries[0]) != list(tabs).index(worn) + 1:
        raise ValueError('Wardrobe must directly follow Worn')
    if language == 'en':
        search = root.find("layout_stack[@name='top_stack']")
        if search is None or search.get('top') is not None or search.get('top_pad') != '4':
            raise ValueError('Original native inventory placement was not restored')


def stage_navigation(source, output, language):
    relative = f'skins/default/xui/{language}/panel_navigation_bar.xml'
    path = output / relative
    original = path if path.is_file() else source / relative
    root = ET.parse(original).getroot()
    panel = root.find(".//layout_panel[@name='navigation_buttons_visibility_panel']")
    if panel is None:
        raise ValueError('Navigation panel missing')
    chat = panel.find("button[@name='pfotenblick_chatgpt']")
    if chat is None:
        raise ValueError('ChatGPT navigation anchor missing')
    for item in panel.findall(f"button[@name='{BUTTON}']"):
        panel.remove(item)
    entry = ET.Element('button', name=BUTTON, label=LABELS[language], tool_tip=TIPS[language],
                       follows='left|top', layout='topleft', height='23', left_pad='6',
                       top_delta='0', width=str(WIDTHS[language]))
    ET.SubElement(entry, 'button.init_callback', function=CALLBACK, parameter=FLOATER)
    panel.insert(list(panel).index(chat) + 1, entry)
    panel.set('right', str(navigation_width(panel, language)))
    path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(root).write(path, encoding='utf-8', xml_declaration=True)


def check(payload, *, require_runtime=False, require_navigation=True):
    if require_runtime and MARKER not in (payload / 'FirestormOS-Pfotenblick.exe').read_bytes():
        raise ValueError('The inventory action tab requires its newly compiled native viewer')
    for language in LABELS:
        path = payload / f'skins/default/xui/{language}/panel_main_inventory.xml'
        validate_panel(ET.parse(path).getroot(), language)
        if require_navigation:
            root = ET.parse(payload / f'skins/default/xui/{language}/panel_navigation_bar.xml').getroot()
            panel = root.find(".//layout_panel[@name='navigation_buttons_visibility_panel']")
            entries = panel.findall(f"button[@name='{BUTTON}']")
            chat = panel.find("button[@name='pfotenblick_chatgpt']")
            if len(entries) != 1 or chat is None or list(panel).index(entries[0]) != list(panel).index(chat) + 1:
                raise ValueError('Wardrobe navigation button must directly follow ChatGPT')
            callback = entries[0].find('button.init_callback')
            if (entries[0].get('label') != LABELS[language] or entries[0].get('width') != str(WIDTHS[language]) or
                    callback is None or callback.get('function') != CALLBACK or callback.get('parameter') != FLOATER):
                raise ValueError(f'Wardrobe navigation button is not bound correctly: {language}')
    return {'version': 2, 'location': 'inventory tabs and navigation bar', 'tab': TAB,
            'after_tab': 'Worn Items', 'button': BUTTON, 'after_button': 'pfotenblick_chatgpt',
            'label_de': LABELS['de'], 'native_selection_guard': True, 'deferred_open': True,
            'native_inventory_layout': True, 'callback': CALLBACK, 'floater': FLOATER}


def stage(source, output, *, require_runtime=True, include_navigation=True):
    if require_runtime and MARKER not in (source / 'FirestormOS-Pfotenblick.exe').read_bytes():
        raise ValueError('An old viewer cannot safely host the new inventory tab')
    for language in LABELS:
        relative = f'skins/default/xui/{language}/panel_main_inventory.xml'
        root = prepare_panel((source / relative).read_bytes(), language)
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        ET.ElementTree(root).write(target, encoding='utf-8', xml_declaration=True)
        if include_navigation:
            stage_navigation(source, output, language)
    return check(output, require_navigation=include_navigation)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('payload', type=Path)
    print(check(parser.parse_args().payload, require_runtime=True))
