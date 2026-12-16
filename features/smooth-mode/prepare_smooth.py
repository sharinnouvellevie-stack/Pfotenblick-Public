"""Stage the reversible performance toggle without changing existing defaults."""
from pathlib import Path
import argparse
import xml.etree.ElementTree as ET

ACTIVE = 'PfotenblickSmoothModeActive'
BUTTON = 'pfotenblick_smooth_toggle'
MENU = 'Pfotenblick Smooth Mode'
MARKER = b'Pfotenblick: reversible smooth mode ready'
VIEWER = 'FirestormOS-Pfotenblick.exe'
ROW = 32
BASE_HEIGHT = 652
PANEL_TOP = 115
SETTINGS = ['AutoTuneFPS', 'AutoTuneLock', 'KeepAutoTuneLock', 'TargetFPS',
            'TuningFPSStrategy', 'AllowSelfImpostor', 'AutoTuneImpostorByDistEnabled',
            'AutoTuneImpostorFarAwayDistance', 'AutoTuneRenderFarClipMin',
            'AutoTuneRenderFarClipTarget', 'RenderAvatarMaxART',
            'RenderAvatarMaxNonImpostors', 'RenderFarClip', 'RenderReflectionDetail']


def setting(root):
    mapping = root.find('map')
    if mapping is None:
        raise ValueError('Viewer settings map missing')
    children = list(mapping)
    matches = [i for i, key in enumerate(children) if key.tag == 'key' and key.text == ACTIVE]
    if len(matches) > 1:
        raise ValueError('Duplicate smooth-mode setting')
    if matches:
        value = children[matches[0] + 1]
        fields = list(value)
        existing = {fields[i].text: fields[i+1].text for i in range(0, len(fields), 2)}
        if existing.get('Type') != 'Boolean' or existing.get('Persist') != '0' or existing.get('Value') != '0':
            raise ValueError('Smooth mode must start off and must not persist as enabled')
        return
    ET.SubElement(mapping, 'key').text = ACTIVE
    value = ET.SubElement(mapping, 'map')
    for key, tag, text in [('Comment', 'string', 'Temporary reversible Pfotenblick graphics tuning; crash recovery is stored next to the selected settings file.'),
                           ('Persist', 'integer', '0'), ('Type', 'string', 'Boolean'), ('Value', 'integer', '0')]:
        ET.SubElement(value, 'key').text = key
        ET.SubElement(value, tag).text = text


def performance_panel(root, language):
    host = root.find("panel[@name='panel_top']")
    if host is None:
        raise ValueError('Performance overview panel missing')
    target = host.find("panel[@name='target_subpanel']")
    if target is None:
        if language != 'de':
            raise ValueError('Performance control panel missing')
        target = ET.SubElement(host, 'panel', name='target_subpanel')
    existing = target.findall(f"button[@name='{BUTTON}']")
    if len(existing) > 1:
        raise ValueError('Duplicate performance toggle')
    if language == 'en' and not existing:
        if root.get('height') != str(BASE_HEIGHT) or target.get('height') != '55':
            raise ValueError('Pinned performance layout changed')
        root.set('height', str(BASE_HEIGHT + ROW))
        host.set('height', str(int(host.get('height')) + ROW))
        target.set('height', str(55 + ROW))
        for panel in root.findall('panel'):
            if panel is host:
                continue
            if panel.get('top') != str(PANEL_TOP):
                raise ValueError('Pinned performance body anchor changed')
            panel.set('top', str(PANEL_TOP + ROW))
    button = existing[0] if existing else ET.SubElement(target, 'button', name=BUTTON)
    button.set('label', 'Flüssiger laufen' if language == 'de' else 'Smooth performance')
    button.set('label_selected', 'Flüssiger laufen: an' if language == 'de' else 'Smooth mode: on')
    button.set('tool_tip',
               'Passt die Grafik automatisch an. Dein Avatar und geschützte Personen bleiben erhalten. Ausschalten stellt die vorherigen Einstellungen wieder her.'
               if language == 'de' else
               'Tune graphics automatically while protecting your avatar and render exceptions. Switch off to restore your previous settings.')
    if language == 'en':
        button.attrib.update(control_name=ACTIVE, follows='left|top', height='23',
                             layout='topleft', left='10', top='58', width='180',
                             is_toggle='true', initial_value='false')
    hint = target.find("text[@name='pfotenblick_smooth_hint']")
    if hint is None:
        hint = ET.SubElement(target, 'text', name='pfotenblick_smooth_hint')
    hint.text = 'Aus: vorherige Einstellungen' if language == 'de' else 'Off restores your previous settings'
    if language == 'en':
        hint.attrib.update(follows='left|top', height='20', layout='topleft',
                           left='200', top='61', width='345', text_color='White')


def menu(root, language):
    world = root.find("menu[@name='World']")
    if world is None:
        raise ValueError('World menu missing')
    nodes = world.findall(f"menu_item_check[@name='{MENU}']")
    if len(nodes) > 1:
        raise ValueError('Duplicate performance menu item')
    if nodes:
        item = nodes[0]
    else:
        anchor = world.find("menu_item_check[@name='Performance']")
        if anchor is None:
            raise ValueError('Native performance menu anchor missing')
        item = ET.Element('menu_item_check', name=MENU)
        world.insert(list(world).index(anchor) + 1, item)
    item.set('label', 'Flüssiger laufen' if language == 'de' else 'Smooth performance')
    if language == 'en' and item.find('menu_item_check.on_click') is None:
        ET.SubElement(item, 'menu_item_check.on_check', function='CheckControl', parameter=ACTIVE)
        ET.SubElement(item, 'menu_item_check.on_click', function='ToggleControl', parameter=ACTIVE)


def check(payload, require_runtime=True):
    if require_runtime and MARKER not in (payload / VIEWER).read_bytes():
        raise ValueError('The reversible performance toggle requires a newly compiled viewer')
    settings = ET.parse(payload / 'app_settings/settings.xml').getroot()
    keys = [key.text for key in settings.find('map').findall('key')]
    if keys.count(ACTIVE) != 1:
        raise ValueError('Reversible smooth-mode control missing')
    setting(settings)
    if any(name not in keys for name in SETTINGS):
        raise ValueError('Native graphics control missing')
    for language in ('en', 'de'):
        xui = payload / f'skins/default/xui/{language}'
        root = ET.parse(xui / 'floater_fs_performance.xml').getroot()
        button = root.find(f"panel[@name='panel_top']/panel[@name='target_subpanel']/button[@name='{BUTTON}']")
        if button is None or button.get('label') != ('Flüssiger laufen' if language == 'de' else 'Smooth performance'):
            raise ValueError('Performance button missing')
        if language == 'en':
            if button.get('control_name') != ACTIVE or button.get('is_toggle') != 'true' or root.get('height') != str(BASE_HEIGHT + ROW):
                raise ValueError('Performance button is not a reversible toggle')
            if any(panel.get('top') != str(PANEL_TOP + ROW) for panel in root.findall('panel') if panel.get('name') != 'panel_top'):
                raise ValueError('Performance content overlaps new toggle')
        world = ET.parse(xui / 'menu_viewer.xml').getroot().find("menu[@name='World']")
        if world is None or len(world.findall(f"menu_item_check[@name='{MENU}']")) != 1:
            raise ValueError('Performance menu toggle missing')
        if language == 'en' and world.find(f"menu_item_check[@name='{MENU}']/menu_item_check.on_click[@function='ToggleControl'][@parameter='{ACTIVE}']") is None:
            raise ValueError('Performance menu is not bound to native setting')
    return {'version': 1, 'reversible': True, 'default_enabled': False,
            'target_fps': 25, 'fps_guarantee': False, 'cache_clear': False,
            'own_avatar_protected': True, 'render_exceptions_protected': True,
            'crash_recovery': True, 'atomic_backup': True,
            'snapshot_settings': SETTINGS,
            'entry_points': ['World menu toggle', 'Graphics performance window']}


def stage(source, output, require_runtime=True):
    if require_runtime and MARKER not in (source / VIEWER).read_bytes():
        raise ValueError('The reversible performance toggle requires a newly compiled viewer')
    relative = 'app_settings/settings.xml'
    original = output / relative if (output / relative).is_file() else source / relative
    tree = ET.parse(original)
    setting(tree.getroot())
    target = output / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    tree.write(target, encoding='utf-8', xml_declaration=True)
    for language in ('en', 'de'):
        for filename, patch in [('menu_viewer.xml', menu), ('floater_fs_performance.xml', performance_panel)]:
            relative = f'skins/default/xui/{language}/{filename}'
            target = output / relative
            original = target if target.is_file() else source / relative
            tree = ET.parse(original)
            patch(tree.getroot(), language)
            target.parent.mkdir(parents=True, exist_ok=True)
            tree.write(target, encoding='utf-8', xml_declaration=True)
    return check(output, require_runtime=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('payload', type=Path)
    args = parser.parse_args()
    print(check(args.payload))
