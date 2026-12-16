"""Integrate the three-home feature into the pinned Firestorm source."""
from pathlib import Path
import shutil
import sys
import xml.etree.ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from source_integration import ensure_cmake_entries


def replace_once(path,before,after):
    text=path.read_text(encoding='utf-8')
    if after in text: return
    if text.count(before)!=1: raise ValueError(f'Expected one home integration anchor: {path}: {before!r}')
    path.write_text(text.replace(before,after),encoding='utf-8')


def apply(source):
    here=Path(__file__).resolve().parent
    target=source/'indra/newview'
    for name in ('home_slots.h','pfotenblickhomes.h','pfotenblickhomes.cpp'):
        shutil.copyfile(here/name,target/name)
    ensure_cmake_entries(target/'CMakeLists.txt','    fsfloatergrouptitles.cpp',('pfotenblickhomes.cpp',))
    ensure_cmake_entries(target/'CMakeLists.txt','    fsfloatergrouptitles.h',('pfotenblickhomes.h','home_slots.h'))
    registry=target/'llviewerfloaterreg.cpp'
    replace_once(registry,'#include "fsfloatergrouptitles.h"','#include "fsfloatergrouptitles.h"\n#include "pfotenblickhomes.h"')
    anchor='    LLFloaterReg::add("fs_group_titles", "floater_fs_group_titles.xml", (LLFloaterBuildFunc)&LLFloaterReg::build<FSFloaterGroupTitles>);'
    replace_once(registry,anchor,anchor+'\n    LLFloaterReg::add("pfotenblick_homes", "floater_pfotenblick_homes.xml", &LLFloaterReg::build<PfotenblickHomes>);')
    settings=target/'app_settings/settings_per_account.xml'
    tree=ET.parse(settings); root=tree.getroot().find('map')
    if not any(k.text=='PfotenblickHomes' for k in root.findall('key')):
        ET.SubElement(root,'key').text='PfotenblickHomes'
        mapping=ET.SubElement(root,'map')
        for key,tag,value in (('Comment','string','Three named Pfotenblick destinations for each grid, saved separately per account.'),('Persist','integer','1'),('Type','string','LLSD')):
            ET.SubElement(mapping,'key').text=key; ET.SubElement(mapping,tag).text=value
        ET.SubElement(mapping,'key').text='Value'; ET.SubElement(mapping,'map')
        tree.write(settings,encoding='utf-8',xml_declaration=True)
    for lang in ('en','de'):
        xui=target/f'skins/default/xui/{lang}'
        shutil.copyfile(here/f'floater_pfotenblick_homes_{lang}.xml',xui/'floater_pfotenblick_homes.xml')
        path=xui/'menu_viewer.xml'; tree=ET.parse(path); world=tree.getroot().find("menu[@name='World']")
        if world is None: raise ValueError('World menu not found')
        if world.find("menu_item_call[@name='Pfotenblick Homes']") is None:
            item=ET.Element('menu_item_call',name='Pfotenblick Homes',label='Meine Zuhause …' if lang=='de' else 'My homes ...')
            if lang=='en':
                ET.SubElement(item,'menu_item_call.on_click',function='Floater.ToggleOrBringToFront',parameter='pfotenblick_homes')
            anchor=world.find("menu_item_call[@name='Set Home to Here']")
            if anchor is None: raise ValueError('Original home menu anchor missing')
            world.insert(list(world).index(anchor)+1,item)
            tree.write(path,encoding='utf-8',xml_declaration=True)
        path=xui/'panel_navigation_bar.xml'; tree=ET.parse(path)
        panel=tree.getroot().find(".//layout_panel[@name='navigation_buttons_visibility_panel']")
        if panel is None: raise ValueError('Navigation buttons panel missing')
        if panel.find("button[@name='pfotenblick_homes']") is None:
            panel.set('right',str(int(panel.get('right'))+96))
            item=ET.Element('button',name='pfotenblick_homes',label='3 Zuhause' if lang=='de' else '3 homes',tool_tip='Deine drei persönlichen Zuhause öffnen.' if lang=='de' else 'Open your three saved homes.')
            if lang=='en':
                item.attrib.update(follows='left|top',height='23',layout='topleft',left_pad='6',top_delta='0',width='90')
                ET.SubElement(item,'button.init_callback',function='Button.SetFloaterToggle',parameter='pfotenblick_homes')
            anchor=panel.find("button[@name='home_btn']")
            if anchor is None: raise ValueError('Original home button missing')
            panel.insert(list(panel).index(anchor)+1,item)
            tree.write(path,encoding='utf-8',xml_declaration=True)
    print('Three homes integrated: account/grid settings, native panel, menu and navigation button.')
