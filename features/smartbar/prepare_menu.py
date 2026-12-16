"""Reorganize the installed viewer menu and follow its native translation tree."""
from collections import Counter
import xml.etree.ElementTree as ET

HEADINGS = ('Me', 'Communicate', 'World', 'BuildTools', 'PBSettings')
GERMAN = ('Mein Avatar', 'Kontakte', 'Welt', 'Bauen', 'Einstellungen')


def actions(root):
    return Counter((e.tag, e.get('function'), e.get('parameter'))
                   for e in root.iter() if e.get('function'))


def arrange(root):
    before = actions(root)
    original = {node: list(node) for node in root.iter()}
    titles = {}

    def title(node, en, de):
        node.set('label', en)
        titles[node] = de
        return node

    def group(name, en, de):
        return title(ET.Element('menu', name=name, tear_off='true'), en, de)

    def take(parent, key):
        node, = [c for c in parent if c.get('name') == key]
        parent.remove(node)
        return node

    def trim(parent):
        for i in reversed(range(len(parent))):
            if parent[i].tag == 'menu_item_separator' and not parent[i].get('name'):
                if not i or i == len(parent)-1 or parent[i-1].tag == 'menu_item_separator':
                    del parent[i]

    def fill(dest, *items):
        for item in items:
            if item is None:
                dest.append(ET.Element('menu_item_separator'))
            elif isinstance(item, str):
                dest.append(pool.pop(item))
            else:
                dest.append(item)

    me, comm, world, build, content, help_menu, rlv, expert, develop = list(root)[:9]
    if [n.get('name') for n in list(root)[:9]] != [
            'Me','Communicate','World','BuildTools','Content','Help','RLVa Main','Advanced','Develop']:
        raise ValueError('Unexpected viewer menu layout')
    root.remove(content)
    root.remove(help_menu)
    settings = group('PBSettings', 'Settings', 'Einstellungen')
    root.insert(4, settings)
    title(me, 'My avatar', 'Mein Avatar')
    title(comm, 'Contacts', 'Kontakte')
    title(expert, 'Expert tools', 'Experten')
    pool = {}
    owners = {}
    for parent in (me, comm, world, build):
        for node in list(parent):
            parent.remove(node)
            if node.tag == 'menu_item_separator' and not node.get('name'):
                continue
            key = node.attrib['name']
            if key in pool:
                raise ValueError(key)
            pool[key] = node
            owners[key] = parent

    stop = take(pool['avhealth'], 'Stop Animating My Avatar')
    title(pool['avhealth'], 'Avatar repairs', 'Avatar reparieren')
    title(pool['Preferences'], 'Graphics, sound and controls', 'Grafik, Ton und Steuerung')
    title(pool['ChangeOutfit'], 'Appearance and outfits', 'Aussehen und Outfits')
    title(pool['Show Build Tools'], 'Open building tools', 'Bauwerkzeuge öffnen')
    mode = take(pool['LandShow'], 'Show Advanced Menu')
    trim(pool['LandShow'])
    title(mode, 'Expert mode', 'Expertenmodus')
    developer = take(expert, 'Debug Mode')
    trim(expert)
    title(developer, 'Show developer menu', 'Entwicklermenü anzeigen')

    pad = title(pool.pop('Pfotenblick Wardrobe'), 'SmartPad wardrobe', 'SmartPad-Kleiderschrank')
    account = group('PBAccount','Account and L$', 'Konto und L$')
    fill(account, 'Manage Account', 'Buy and Sell L$', 'Membership', 'MarketplaceListings',
         take(content,'LindenXchange'))
    fill(me, 'Profile', 'Inventory', pad, 'NowWearing', 'ChangeOutfit', 'Take Off >',
         None, stop, 'avhealth', 'Movement', 'HoverHeight', 'Camera Controls',
         None, 'Take Snapshot', account)
    fill(comm, 'Status', 'Nearby Chat', 'Conversations', 'Pfotenblick ChatGPT', None, 'My Friends', 'My Groups',
         'Radar', 'Nearby Voice', None, 'Conversation Log...', 'Block List')
    land = group('PBLand', 'Land and regions', 'Land und Regionen')
    fill(land,'Place Profile','About Land','RegionEstate','My Land','Linden Home','Buy Land')
    fill(world, 'Teleport Home','Pfotenblick Homes','Set Home to Here','Teleport History','Places','Create Landmark Here',
         None,'World Map','Mini-Map',take(content,'Search'), 'Destinations','Events',
         take(content,'SL Marketplace'),None,'Environment','photo_and_video',land,'Pfotenblick Smooth Mode')
    fill(build,'Show Build Tools','Select Tool','Upload',None,'Link','Unlink','Edit Linked Parts',
         'Focus on Selection','Zoom to Selection',None,'Undo','Redo')
    fill(settings,'Preferences','Performance','Toolbar Buttons','Show HUD Attachments',
         'Show User Interface',None,mode,developer,None,help_menu,'Quit')
    support = group('PBSupport', 'Support and community', 'Support und Community')
    for name in ('Firestorm Wiki','firestorm_support_group','Firestorm Classes Schedule',
                 'Firestorm Events Calendar','whitelist_folders','Enable Sysinfo Button'):
        support.append(take(help_menu, name))
    trim(help_menu)
    trim(content)

    extras = group('PBExtras','More tools','Weitere Werkzeuge')
    for parent in (me,comm,world,build):
        sub = group('PBMore'+parent.get('name'),parent.get('label'),
                    GERMAN[HEADINGS.index(parent.get('name'))])
        for key in list(pool):
            if owners[key] is parent:
                sub.append(pool.pop(key))
        extras.append(sub)
    extras.extend([content, support])
    expert.insert(0, extras)
    expert.insert(1, ET.Element('menu_item_separator'))
    if pool or actions(root) != before:
        raise ValueError('Lost or duplicated a native menu command')
    if tuple(m.get('name') for m in root[:5]) != HEADINGS:
        raise ValueError('Invalid menu order')
    return original, titles


def translate(root, original, titles, local, german):
    # Reparent translated branches with their original callbacks and URL parameters.
    translated = {}
    def match(node, override):
        translated[node] = override
        for child in original[node]:
            if child.tag != 'menu' and not child.tag.startswith('menu_item_'):
                continue
            if child.get('name'):
                found = next((x for x in override if x.get('name') == child.get('name')), None)
                if found is not None:
                    match(child, found)
    match(root, local)

    def project(node):
        old = translated.get(node)
        if node.tag not in ('menu','menu_bar') or (
                node in original and original[node] == list(node) and node not in titles):
            if not (german and node in titles):
                return old
        result = ET.Element(node.tag, dict(old.attrib) if old is not None else {'name':node.attrib['name']})
        if german and node in titles:
            result.set('label',titles[node])
        if node.tag in ('menu','menu_bar'):
            for child in node:
                if child.get('name'):
                    part = project(child)
                    if part is not None:
                        result.append(part)
        elif old is not None:
            result.extend(old)
        return result if len(result) or 'label' in result.attrib else None
    return project(root)


def stage_menu(source, overlay):
    def read(rel):
        return overlay/rel if (overlay/rel).exists() else source/rel

    def write(rel, node):
        path = overlay/rel
        path.parent.mkdir(parents=True, exist_ok=True)
        ET.ElementTree(node).write(path, encoding='utf-8', xml_declaration=True)

    en = 'skins/default/xui/en/menu_viewer.xml'
    root = ET.parse(read(en)).getroot()
    original, titles = arrange(root)
    write(en,root)
    for path in (source/'skins/default/xui').glob('*/menu_viewer.xml'):
        lang = path.parent.name
        if lang == 'en':
            continue
        rel = path.relative_to(source)
        local = ET.parse(read(rel)).getroot()
        result = translate(root, original, titles, local, lang=='de')
        if result is not None:
            write(rel,result)
    de = ET.parse(overlay/'skins/default/xui/de/menu_viewer.xml').getroot()
    if tuple(m.get('label') for m in de[:5]) != GERMAN:
        raise ValueError('German menu mismatch')
    theme = 'skins/firestorm/themes/pfotenblick_neko/colors.xml'
    colors = ET.parse(read(theme)).getroot()
    for name, value in {'MenuBarBgColor':'0.155 0.095 0.215 0.88',
                        'MenuDefaultBgColor':'0.115 0.085 0.16 0.96',
                        'MenuItemHighlightBgColor':'0.42 0.255 0.595 0.98'}.items():
        colors.find(f"color[@name='{name}']").set('value',value)
    write(theme,colors)
