"""Hide the two unwanted navigation buttons and reclaim their horizontal space."""
from pathlib import Path
import argparse
import xml.etree.ElementTree as ET
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'chatgpt-chat'))
from prepare_chat import navigation_width

HIDDEN = ('About_Land', 'PersonalLighting')
VISIBLE = ('back_btn', 'forward_btn', 'home_btn', 'pfotenblick_homes', 'pfotenblick_chatgpt')
WIDTH = 296
WARDROBE = 'pfotenblick_wardrobe_button'


def navigation_panel(root):
    panel = root.find(".//layout_panel[@name='navigation_buttons_visibility_panel']")
    if panel is None:
        raise ValueError('Navigation buttons panel missing')
    return panel


def validate(root, language):
    panel = navigation_panel(root)
    expected_width = navigation_width(panel, language)
    if panel.get('right') != str(expected_width):
        raise ValueError(f'Unused navigation space remains: {language}')
    for name in HIDDEN:
        nodes = panel.findall(f"button[@name='{name}']")
        if len(nodes) != 1:
            raise ValueError(f'Native navigation control must remain available: {name}')
        for key, value in {'visible': 'false', 'width': '0', 'left': str(expected_width), 'tab_stop': 'false'}.items():
            if nodes[0].get(key) != value:
                raise ValueError(f'Unwanted navigation control is still visible or occupies space: {language} {name}')
    for name in VISIBLE:
        nodes = panel.findall(f"*[@name='{name}']")
        if len(nodes) != 1 or nodes[0].get('visible', 'true') != 'true':
            raise ValueError(f'Required navigation button missing: {language} {name}')
    visible = VISIBLE + ((WARDROBE,) if panel.find(f"button[@name='{WARDROBE}']") is not None else ())
    if language == 'en':
        right = 0
        for node in panel:
            if node.get('name') not in visible:
                continue
            left = int(node.get('left')) if node.get('left') is not None else right + int(node.get('left_pad', '0'))
            right = left + int(node.get('width'))
        if right != expected_width:
            raise ValueError('Navigation width no longer matches the visible controls')
    location = root.find(".//layout_panel[@name='location_bar_visibility_panel']")
    if location is None or language == 'en' and location.get('auto_resize') != 'true':
        raise ValueError('Location bar must retain its available space')


def check(payload):
    widths = {}
    has_wardrobe = []
    for language in ('en', 'de'):
        path = payload / f'skins/default/xui/{language}/panel_navigation_bar.xml'
        root = ET.parse(path).getroot()
        validate(root, language)
        panel = navigation_panel(root)
        widths[language] = int(panel.get('right'))
        has_wardrobe.append(panel.find(f"button[@name='{WARDROBE}']") is not None)
    if len(set(has_wardrobe)) != 1:
        raise ValueError('Navigation entry differs between languages')
    visible = VISIBLE + ((WARDROBE,) if has_wardrobe[0] else ())
    return {'version': 2 if has_wardrobe[0] else 1, 'hidden_buttons': list(HIDDEN), 'visible_buttons': list(visible),
            'button_panel_width': widths['en'], 'button_panel_widths': widths,
            'reclaimed_pixels': {'en': 117, 'de': 147},
            'native_controls_retained': True}


def stage(source, output):
    for language in ('en', 'de'):
        relative = f'skins/default/xui/{language}/panel_navigation_bar.xml'
        target = output / relative
        original = target if target.is_file() else source / relative
        root = ET.parse(original).getroot()
        panel = navigation_panel(root)
        # Compute after hiding both controls so older and newer entry layouts
        # use the same verified width calculation.
        for name in HIDDEN:
            button = panel.find(f"button[@name='{name}']")
            if button is None:
                raise ValueError(f'Native navigation control missing: {name}')
            button.attrib.update(visible='false', width='0')
        expected_width = navigation_width(panel, language)
        for name in HIDDEN:
            button = panel.find(f"button[@name='{name}']")
            if button is None:
                raise ValueError(f'Native navigation control missing: {name}')
            # Native callbacks still look up these controls. Keep them as
            # invisible, unfocusable controls with no horizontal footprint.
            button.attrib.update(visible='false', tab_stop='false', mouse_opaque='false',
                                 width='0', left=str(expected_width), top='0')
            for key in ('left_pad', 'right', 'top_delta'):
                button.attrib.pop(key, None)
        panel.set('right', str(expected_width))
        validate(root, language)
        target.parent.mkdir(parents=True, exist_ok=True)
        ET.ElementTree(root).write(target, encoding='utf-8', xml_declaration=True)
    return check(output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('payload', type=Path)
    print(check(parser.parse_args().payload))
