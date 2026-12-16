"""Provider-neutral preview panel; not yet enabled in the viewer."""
from pathlib import Path
import xml.etree.ElementTree as ET

TEXT={
'en':{'title':'Writing help','intro':'Review a correction before putting it back into your chat draft.',
      'original_label':'Your draft','suggestion_label':'Suggestion','request':'Check text','apply':'Use suggestion','discard':'Discard',
      'connect':'Connect AI','status':'Choose an AI connection to check whole sentences.',
      'note':'Use suggestion changes your draft. You still send the chat message yourself.'},
'de':{'title':'Schreibhilfe','intro':'Prüfe den Vorschlag, bevor du ihn in deinen Chatentwurf übernimmst.',
      'original_label':'Dein Entwurf','suggestion_label':'Vorschlag','request':'Text prüfen','apply':'Übernehmen','discard':'Verwerfen',
      'connect':'KI verbinden','status':'Für ganze Sätze muss die KI-Anbindung noch eingerichtet werden.',
      'note':'Übernehmen ändert deinen Entwurf. Deine Chatnachricht sendest du weiterhin selbst.'}}

def generate(folder):
 for lang,labels in TEXT.items():
    base={'name':'pfotenblick_writing','title':labels['title']}
    if lang=='en': base.update(width='660',height='586',can_resize='false',can_minimize='true',can_close='true',save_rect='true',save_visibility='false',single_instance='true',reuse_instance='true',positioning='centered',layout='topleft')
    root=ET.Element('floater',base)
    for name,top,height,text in (('intro',34,36,labels['intro']),('original_label',77,20,labels['original_label']),('suggestion_label',272,20,labels['suggestion_label']),('status',480,36,labels['status']),('note',555,28,labels['note'])):
      attrs={'name':name}
      if lang=='en': attrs.update(left='14',top=str(top),height=str(height),width='632',wrap='true',layout='topleft',follows='left|top')
      ET.SubElement(root,'text',attrs).text=text
    if lang=='en':
      for name,top in (('original',102),('suggestion',297)):
       ET.SubElement(root,'text_editor',name=name,left='14',top=str(top),height='166',width='632',read_only='true',word_wrap='true',allow_scroll='true',layout='topleft',follows='left|top')
    for name,left,width,label in (('connect',14,122,labels['connect']),('request',144,150,labels['request']),('apply',382,122,labels['apply']),('discard',512,134,labels['discard'])):
      attrs={'name':name,'label':label}
      if lang=='en': attrs.update(left=str(left),top='523',height='25',width=str(width),layout='topleft',follows='left|top')
      if lang=='en' and name in ('request','apply'): attrs['enabled']='false'
      ET.SubElement(root,'button',attrs)
    ET.indent(root);ET.ElementTree(root).write(folder/f'floater_pfotenblick_writing_{lang}.xml',encoding='utf-8',xml_declaration=True)

if __name__=='__main__': generate(Path(__file__).parent)
