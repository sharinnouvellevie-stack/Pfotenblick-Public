"""Integrate the explicit AI catalogue bridge into the real wardrobe."""
from pathlib import Path
import shutil
import sys
import xml.etree.ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from source_integration import ensure_cmake_entries
from ai_ui import TEXT, TEXT_SHORTCUT, panel, text_panel

MARKER = b'Pfotenblick: local wardrobe export ready'
TEXT_MARKER = b'Pfotenblick: selected outfit text shortcut ready'
RUNTIME_FILES = ('PfotenblickKI.exe', 'LICENSES/Pfotenblick-KI/NOTICE.txt')


def replace_once(path, before, after):
    value=path.read_text(encoding='utf-8')
    if after in value:return
    if value.count(before)!=1:raise ValueError(f'AI integration anchor missing: {path}: {before}')
    path.write_text(value.replace(before,after),encoding='utf-8')


def stage_ui(source, output):
    for lang in ('en','de'):
        relative=f'skins/default/xui/{lang}/floater_pfotenblick_inventory.xml'
        target=output/relative
        original=target if target.is_file() else source/relative
        tree=ET.parse(original);root=tree.getroot()
        tabs=root.find("tab_container[@name='inventory_tabs']")
        if tabs is None:raise ValueError('Wardrobe tabs missing')
        for old in tabs.findall("panel[@name='ai_share_tab']"):tabs.remove(old)
        tabs.append(panel(lang))
        for old in tabs.findall("panel[@name='ai_outfit_text_tab']"):tabs.remove(old)
        tabs.append(text_panel(lang))
        outfits=tabs.find("panel[@name='outfits_tab']")
        if outfits is None:raise ValueError('Outfits tab missing')
        for old in outfits.findall("button[@name='ai_mark_photo']"):outfits.remove(old)
        ET.SubElement(outfits,'button',name='ai_mark_photo',label=TEXT[lang]['mark'],left='476',top='408',width='320',height='26',follows='left|bottom',layout='topleft')
        for old in outfits.findall("button[@name='ai_mark_text']"):outfits.remove(old)
        ET.SubElement(outfits,'button',name='ai_mark_text',label=TEXT_SHORTCUT[lang]['mark'],left='476',top='443',
                      width='320',height='26',follows='left|bottom',layout='topleft',enabled='false')
        hint=outfits.find("text[@name='outfit_hint']")
        if hint is not None:hint.attrib.update(width='450',follows='left|bottom')
        for key,value in {**TEXT[lang], **TEXT_SHORTCUT[lang]}.items():
            if not key.startswith('ai_'):continue
            for old in root.findall(f"floater.string[@name='{key}']"):root.remove(old)
            ET.SubElement(root,'floater.string',name=key).text=value
        target.parent.mkdir(parents=True,exist_ok=True)
        tree.write(target,encoding='utf-8',xml_declaration=True)


def apply(source):
    here=Path(__file__).resolve().parent
    target=source/'indra/newview'
    for name in ('pfotenblickai.h','pfotenblickai.cpp'):shutil.copyfile(here/name,target/name)
    ensure_cmake_entries(target/'CMakeLists.txt','    pfotenblickinventory.cpp',('pfotenblickai.cpp',))
    ensure_cmake_entries(target/'CMakeLists.txt','    pfotenblickinventory.h',('pfotenblickai.h',))
    stage_ui(target,target)
    print('Explicit AI catalogue bridge integrated with selected photos and native controls.')


def check(payload, *, require_runtime=True):
    if require_runtime:
        executable = (payload/'FirestormOS-Pfotenblick.exe').read_bytes()
        if MARKER not in executable or TEXT_MARKER not in executable:raise ValueError('AI sharing requires the new native viewer')
        for name in RUNTIME_FILES:
            if not (payload/name).is_file():raise ValueError(f'Missing AI connection runtime: {name}')
    for lang in ('en','de'):
        root=ET.parse(payload/f'skins/default/xui/{lang}/floater_pfotenblick_inventory.xml').getroot()
        for name in ('ai_share_tab','ai_mark_photo','ai_photos','ai_sync','ai_open_chat','ai_status','ai_outfit_text_tab','ai_mark_text','ai_text_outfits','ai_remove_text','ai_copy_text','ai_text_status'):
            if len(root.findall(f".//*[@name='{name}']"))!=1:raise ValueError(f'Missing/ambiguous AI control: {lang} {name}')
    return {'version':1,
            'index_path':'export/index.json','explicit_sync':False,'local_only':True,'selected_images_only':True,
            'max_images':12,'read_only_catalogue':True,'live_inventory_access':False,'model_api':False,
            'automatic_upload':False}


def stage(source,output,repo):
    executable = (source/'FirestormOS-Pfotenblick.exe').read_bytes()
    if MARKER not in executable or TEXT_MARKER not in executable:raise ValueError('AI sharing needs a fresh native build')
    stage_ui(source,output)
    runtime=repo/'build/ai-inventory/runtime'
    for name in RUNTIME_FILES:
        if not (runtime/name).is_file():raise ValueError(f'Missing packaged AI runtime: {name}')
    shutil.copytree(runtime,output,dirs_exist_ok=True)
    return check(output,require_runtime=False)
