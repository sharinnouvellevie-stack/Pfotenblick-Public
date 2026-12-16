"""Build the Pfotenblick toolbar from native commands. Never edit account files."""
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw

ORDER = ('chat', 'pb_contacts', 'inventory', 'pb_smartpad', 'search', 'map',
         'view', 'pb_audio', 'stop_animations', 'preferences')
# A saved command ID takes precedence over every skin default. Register
# the retired buttons only under opt-in IDs so LLToolBarView skips stale
# references while the native toybox keeps the original actions available.
OPT_IN = ('people', 'appearance', 'animationoverride')
PANELS = {
    'pb_contacts': ('imcontacts', 'Freunde und Gruppen', 'Friends and groups'),
    'pb_smartpad': ('pfotenblick_inventory', 'SmartPad – Kleiderschrank', 'SmartPad wardrobe'),
    'pb_audio': ('fs_volume_controls', 'Musik und Lautstärke', 'Music and volume'),
}
SKINS = ('skins/default', 'skins/firestorm', 'skins/firestorm/themes/pfotenblick_neko')


def icon(key):
    im = Image.new('RGBA', (192, 192))
    d = ImageDraw.Draw(im)
    white = '#fff6ff'
    def pts(*coords):
        return tuple(round(x * 8) for x in coords)
    def line(*coords):
        d.line(pts(*coords), fill=white, width=15, joint='curve')
    def ring(x, y, r, solid=False):
        d.ellipse(pts(x-r, y-r, x+r, y+r), outline=white, width=15,
                  fill=white if solid else None)
    if key == 'chat':
        line(6,4,18,4,21,7,21,15,18,18,11,18,6,21,6,18,3,15,3,7,6,4)
        for x in (8,12,16):
            ring(x,11,1,True)
    elif key == 'pb_contacts':
        # Address book, distinct from the old two-person People glyph.
        d.rounded_rectangle(pts(5,3,20,21),radius=22,outline=white,width=14)
        for y in (7,12,17):
            line(2,y,7,y)
        ring(13,9,2.1,True)
        line(9,17,10,14,13,13,16,14,17,17)
    elif key == 'inventory':
        line(3,7,12,3,21,7,21,17,12,21,3,17,3,7,12,11,21,7)
        line(12,11,12,21)
        line(8,5,16,9,16,13)
    elif key == 'pb_smartpad':
        d.arc(pts(9,3,15,9),180,450,white,15)
        line(12,9,12,11,22,17,21,19,3,19,2,17,12,11)
    elif key == 'search':
        ring(10,10,6.8)
        line(15,15,21,21)
    elif key == 'map':
        line(3,6,9,3,15,6,21,3,21,18,15,21,9,18,3,21,3,6)
        line(9,3,9,18)
        line(15,6,15,21)
    elif key == 'view':
        line(3,7,8,7,10,4,14,4,16,7,21,7,21,19,3,19,3,7)
        ring(12,13,3.5)
    elif key == 'pb_audio':
        line(8,18,8,6,20,3,20,15)
        line(8,10,20,7)
        ring(5.5,18,3,True)
        ring(17.5,15,3,True)
    elif key == 'stop_animations':
        d.ellipse(pts(0.5,0.5,23.5,23.5),fill='#ff237e',outline=white,width=10)
        d.rounded_rectangle(pts(7,7,17,17),radius=10,fill='white')
    elif key == 'preferences':
        for y,x in ((5,8),(12,16),(19,10)):
            line(3,y,x-2,y)
            ring(x,y,2.2)
            line(x+2,y,21,y)
    else:
        raise KeyError(key)
    return im.resize((24,24), Image.Resampling.LANCZOS)


def stage_bar(source, overlay):
    def read(rel):
        path = overlay / rel
        return path if path.exists() else source / rel
    def save(root, rel):
        path = overlay / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        ET.ElementTree(root).write(path, encoding='utf-8', xml_declaration=True)

    cfg = 'app_settings/commands.xml'
    commands = ET.parse(read(cfg)).getroot()
    for old in OPT_IN:
        cmd, = commands.findall(f"command[@name='{old}']")
        cmd.set('name', 'pb_optional_' + old)
    for key, (panel, de, en) in PANELS.items():
        cmd = ET.SubElement(commands, 'command', name=key, available_in_toybox='true',
                            label_ref='PB25_'+key, tooltip_ref='PB25_'+key,
                            execute_function='Floater.Toggle', execute_parameters=panel,
                            is_running_function='Floater.IsOpen', is_running_parameters=panel)
        if key == 'pb_smartpad':
            cmd.attrib.update(is_enabled_function='RLV.EnableIfNot', is_enabled_parameters='showinv')
    for lang in ('de', 'en'):
        rel = f'skins/default/xui/{lang}/strings.xml'
        data = read(rel).read_bytes()
        before, end, after = data.rpartition(b'</strings>')
        if not end:
            raise ValueError(rel)
        labels = ''.join(f'  <string name="PB25_{key}">{item[1 if lang == "de" else 2]}</string>\n'
                         for key, item in PANELS.items())
        (overlay / rel).parent.mkdir(parents=True, exist_ok=True)
        (overlay / rel).write_bytes(before + labels.encode() + end + after)

    maps = {skin+'/textures/textures.xml': ET.parse(overlay / skin / 'textures/textures.xml').getroot()
            for skin in (SKINS[0], SKINS[2])}
    for key in ORDER:
        cmd, = commands.findall(f"command[@name='{key}']")
        if key == 'stop_animations' and (cmd.get('execute_function'), cmd.get('execute_parameters')) != ('Tools.StopAllAnimations','stop'):
            raise ValueError('Unexpected stop action')
        name = 'PB25_Icon_' + key
        cmd.set('icon', name)
        file = 'pfotenblick/' + name + ('_27.png' if key == 'pb_contacts' else '.png')
        for root in maps.values():
            ET.SubElement(root, 'texture', name=name, file_name=file, preload='true')
        img = icon(key)
        for skin in SKINS:
            dst = overlay / skin / 'textures' / file
            dst.parent.mkdir(parents=True, exist_ok=True)
            img.save(dst)
    save(commands, cfg)
    for rel, root in maps.items():
        save(root, rel)

    paths = {skin+'/toolbars.xml' for skin in SKINS[:2]}
    paths.update(p.relative_to(source).as_posix() for p in (source/'skins').glob('*/toolbars.xml'))
    for path in sorted(paths):
        original = read(path)
        root = ET.parse(original if original.exists() else read('skins/default/toolbars.xml')).getroot()
        bottom = root.find('bottom_toolbar')
        bottom.clear()
        bottom.attrib.update(button_alignment='center', button_display_mode='icons_only', button_layout_style='none')
        for side in ('left_toolbar','right_toolbar'):
            for item in root.findall(side+'/command'):
                if item.get('name') in ORDER + OPT_IN:
                    root.find(side).remove(item)
        for key in ORDER:
            ET.SubElement(bottom, 'command', name=key)
        save(root, path)

    path = 'skins/default/xui/en/panel_toolbar_view.xml'
    root = ET.parse(read(path)).getroot()
    bar = root.find(".//toolbar[@name='toolbar_bottom']")
    bar.attrib.update({'button_panel.bg_opaque_image':'Rounded_Rect',
                       'button_panel.bg_opaque_image_overlay':'0.18 0.11 0.24 0.86',
                       'pad_between':'4', 'pad_left':'6', 'pad_right':'6',
                       'pad_top':'3', 'pad_bottom':'3',
                       'button_icon.desired_height':'32',
                       'button_icon.button_width.min':'42', 'button_icon.button_width.max':'54',
                       'button_icon.image_top_pad':'3', 'button_icon.image_bottom_pad':'3',
                       'button_icon.image_unselected':'Rounded_Rect',
                       'button_icon.image_color':'0.32 0.23 0.42 0.65'})
    save(root, path)
