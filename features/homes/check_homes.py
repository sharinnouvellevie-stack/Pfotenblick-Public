"""Validate that the packaged native viewer and all three-home entry points agree."""
from pathlib import Path
import argparse
import json
import shutil
import xml.etree.ElementTree as ET

FILES=('app_settings/settings_per_account.xml',
       'skins/default/xui/en/floater_pfotenblick_homes.xml','skins/default/xui/de/floater_pfotenblick_homes.xml',
       'skins/default/xui/en/menu_viewer.xml','skins/default/xui/de/menu_viewer.xml',
       'skins/default/xui/en/panel_navigation_bar.xml','skins/default/xui/de/panel_navigation_bar.xml')
MARKER=b'Pfotenblick: three-home destinations ready'

def check(payload):
    binary=payload/'FirestormOS-Pfotenblick.exe'
    if binary.is_file():
        assert MARKER in binary.read_bytes(), 'Viewer does not contain the native three-home implementation'
    settings=ET.parse(payload/FILES[0]).getroot().find('map')
    nodes=list(settings)
    keys=[n.text for n in nodes if n.tag=='key']
    assert keys.count('PfotenblickHomes')==1
    value=nodes[next(i for i,n in enumerate(nodes) if n.tag=='key' and n.text=='PfotenblickHomes')+1]
    assert value.find("key[.='Value']") is not None
    ui=ET.parse(payload/FILES[1]).getroot()
    assert ui.get('height')=='444' and ui.get('width')=='590'
    for slot in range(1,4):
        panel=ui.find(f"panel[@name='slot_{slot}']"); assert panel is not None
        assert int(panel.get('top'))+int(panel.get('height'))<=380
        assert panel.find(f"line_editor[@name='name_{slot}']") is not None
        for action in ('save','travel','clear'):
            button=panel.find(f"button[@name='{action}_{slot}']");assert button is not None
            assert int(button.get('left'))+int(button.get('width'))<=580
    assert len(ui.findall('panel'))==3
    german=ET.parse(payload/FILES[2]).getroot()
    for name in (n.get('name') for n in ui.findall('floater.string')):
        assert german.find(f"floater.string[@name='{name}']") is not None
    for lang in ('en','de'):
        xui=payload/f'skins/default/xui/{lang}'
        world=ET.parse(xui/'menu_viewer.xml').getroot().find("menu[@name='World']")
        assert len(world.findall("menu_item_call[@name='Pfotenblick Homes']"))==1
        assert world.find("menu_item_call[@name='Set Home to Here']") is not None
        nav=ET.parse(xui/'panel_navigation_bar.xml').getroot().find(".//layout_panel[@name='navigation_buttons_visibility_panel']")
        assert len(nav.findall("button[@name='pfotenblick_homes']"))==1
        assert nav.find("button[@name='home_btn']") is not None
        chat = nav.find("button[@name='pfotenblick_chatgpt']")
        chat_width = 0 if chat is None else int(chat.get('width')) + int(chat.get('left_pad'))
        expected_width = (319 if lang == 'en' else 349) + chat_width
        wardrobe = nav.find("button[@name='pfotenblick_wardrobe_button']")
        if wardrobe is not None:
            expected_width += int(wardrobe.get('width')) + int(wardrobe.get('left_pad'))
        for name, original_width in (('About_Land', 43), ('PersonalLighting', 60 if lang == 'en' else 90)):
            button = nav.find(f"button[@name='{name}']")
            if button is not None and button.get('visible') == 'false':
                assert button.get('width') == '0'
                expected_width -= original_width + 7
        assert int(nav.get('right')) == expected_width
        if lang=='en':
            assert world.find("menu_item_call[@name='Pfotenblick Homes']/menu_item_call.on_click").get('parameter')=='pfotenblick_homes'
            assert nav.find("button[@name='pfotenblick_homes']/button.init_callback").get('parameter')=='pfotenblick_homes'
    return {'version':1,'slots':3,'per_account':True,'per_grid':True,'entry_points':['navigation button','World menu'],'native_implementation':binary.is_file()}

def stage(source,overlay):
    result=check(source)
    if not result['native_implementation']: raise ValueError('Native home build required')
    for name in FILES:
        path=overlay/name;path.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source/name,path)
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('payload',type=Path)
    print(json.dumps(check(p.parse_args().payload)))
