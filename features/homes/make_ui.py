"""Generate the fixed three-slot panel and its German localization."""
from pathlib import Path
import xml.etree.ElementTree as ET
STRINGS = {
'en': {'home_prefix':'Home','instructions':'Stand at one of your places, enter a name and click Save here.',
'not_ready':'Your homes are available after logging in.','data_invalid':'Saved homes could not be read. No saved places were changed.',
'saved':'Place saved, including its height.','renamed':'Name saved.','cleared':'Destination removed. Its name was kept.',
'save_failed':'Saved for this session; the settings file could not be written.',
'invalid_location':'This location could not be saved.','travelling':'Looking up your destination ...',
'region_unavailable':'The region did not respond. Please try again later.','empty':'No place saved yet.','hidden':'Location hidden.'},
'de': {'home_prefix':'Zuhause','instructions':'An einem deiner Orte stehen, einen Namen eingeben und auf „Hier speichern“ klicken.',
'not_ready':'Deine Zuhause sind nach der Anmeldung verfügbar.','data_invalid':'Die gespeicherten Ziele konnten nicht gelesen werden. Es wurde nichts verändert.',
'saved':'Ort gespeichert – auch die Höhe.','renamed':'Name gespeichert.','cleared':'Ziel entfernt. Der Name bleibt erhalten.',
'save_failed':'Für diese Sitzung gespeichert; die Einstellungsdatei konnte nicht geschrieben werden.',
'invalid_location':'Dieser Standort konnte nicht gespeichert werden.','travelling':'Dein Ziel wird gesucht …',
'region_unavailable':'Die Region antwortet gerade nicht. Bitte später erneut versuchen.','empty':'Noch kein Ort gespeichert.','hidden':'Standort ausgeblendet.'}}

def generate(folder):
    for lang in ('en','de'):
        german=lang=='de'
        attrs={'name':'pfotenblick_homes','title':'Meine Zuhause' if german else 'My homes'}
        if not german:
            attrs.update(width='590',height='444',can_resize='false',can_minimize='true',can_close='true',
                         save_rect='true',save_visibility='false',single_instance='true',reuse_instance='true',layout='topleft',positioning='centered')
        root=ET.Element('floater',attrs)
        for name,value in STRINGS[lang].items(): ET.SubElement(root,'floater.string',name=name).text=value
        if not german: ET.SubElement(root,'icon',name='paw',image_name='Home_Off',left='14',top='31',width='25',height='25',layout='topleft')
        for name,value,extra in (
            ('heading','Deine drei Lieblingsplätze' if german else 'Your three favourite places',dict(left='48',top='31',height='24',width='520',font='SansSerifBig',font_style='BOLD')),
            ('intro',STRINGS[lang]['instructions'],dict(left='14',top='62',height='34',width='560',wrap='true')),
            ('status','',dict(left='14',top='384',height='42',width='560',wrap='true'))):
            p={'name':name}
            if not german: p.update(extra,layout='topleft',follows='left|top')
            ET.SubElement(root,'text',p).text=value
        for i in range(1,4):
            panel=ET.SubElement(root,'panel',{'name':f'slot_{i}',**({} if german else dict(left='0',top=str(103+(i-1)*92),height='84',width='590',layout='topleft',follows='left|top'))})
            if not german:
                ET.SubElement(panel,'line_editor',name=f'name_{i}',left='14',top='0',height='24',width='222',max_length_chars='40',commit_on_focus_lost='true',layout='topleft')
                ET.SubElement(panel,'text',name=f'location_{i}',left='14',top='35',height='22',width='560',use_ellipses='true',wrap='false',layout='topleft')
            for name,label,tip,left,width in (
                ('save','Hier speichern' if german else 'Save here','Aktuellen Standort für diesen Platz speichern (ersetzt das bisherige Ziel).' if german else 'Save your current location in this slot, replacing its previous destination.','246','118'),
                ('travel','Hinreisen' if german else 'Travel','Zum gespeicherten Ort teleportieren.' if german else 'Teleport to this saved place.','372','96'),
                ('clear','Leeren' if german else 'Clear','Nur dieses Ziel entfernen; der Name bleibt erhalten.' if german else 'Remove only this destination, keeping its name.','476','98')):
                p=dict(name=f'{name}_{i}',label=label,tool_tip=tip)
                if not german: p.update(left=left,top='0',height='24',width=width,layout='topleft')
                ET.SubElement(panel,'button',p)
        ET.indent(root)
        ET.ElementTree(root).write(folder/f'floater_pfotenblick_homes_{lang}.xml',encoding='utf-8',xml_declaration=True)
if __name__=='__main__': generate(Path(__file__).parent)
