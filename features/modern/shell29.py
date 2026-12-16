"""Apply Pfotenblick's compact shell to the packaged native controls."""
import os
from pathlib import Path
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw, ImageFont
from modern import SKINS, XUI
from prepare_smartbar import ORDER, icon

LABELS = ('Chat','Kontakte','Inventar','SmartPad','Suche','Karte','Kamera','Musik',
          'Animationen stoppen','Einstellungen')


def badge(key, label):
    # The native button scales the overlay to its content box, including at high DPI.
    fonts = Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
    font = fonts/'seguisb.ttf'
    if not font.exists():
        font=fonts/'segoeui.ttf'
    face = str(font) if font.exists() else 'DejaVuSans.ttf'
    stop = key=='stop_animations'
    w = 194 if stop else (100 if key=='preferences' else 80)
    im=Image.new('RGBA',(w*2,104))
    d=ImageDraw.Draw(im)
    if stop:
        d.rounded_rectangle((1,10,w*2-2,94),radius=42,fill='#c81562',outline='#ff86bf',width=2)
        d.rounded_rectangle((26,39,52,65),radius=4,fill='white')
        d.text((w+24,50),label,font=ImageFont.truetype(face,28),fill='white',anchor='mm')
    else:
        tile=icon(key).resize((48,48),Image.Resampling.LANCZOS)
        ink='#e0a1ff' if key=='pb_smartpad' else '#fff8ff'
        im.paste(ink,(w-24,5,w+24,53),tile.getchannel('A'))
        d.text((w,76),label,font=ImageFont.truetype(face,24),fill=ink,anchor='mm')
    return im


def dock(root):
    def item(name):
        return root.find(f".//*[@name='{name}']")
    bottom=item('bottom_toolbar_panel')
    chat=item('chat_bar_stack')
    area=item('chat_bar_stand_fly_container_panel')
    native=item('toolbar_panel')
    chat.remove(native)
    # No persisted split from old accounts. Equal flexible margins keep chat centered.
    bottom.attrib.update(height='146',min_dim='146')
    chat.attrib.update(top='0',height='74',follows='left|right|top',save_sizes='false',
                       animate='false',resize_bar_overlap='0')
    area.attrib.pop('right',None)
    area.attrib.update(width='458',height='74',min_dim='458',auto_resize='false',user_resize='false')
    for index,name in [(0,'PBStartSpace'),(2,'PBEndSpace')]:
        chat.insert(index,ET.Element('layout_panel',name=name,auto_resize='true',user_resize='false',
                                    min_dim='0',width='283',height='74',mouse_opaque='false'))
    item('chat_bar_stand_fly_stack').set('height','74')
    item('chat_bar_layout_panel').set('height','42')
    item('default_chat_bar').attrib.update(top='7',height='28',left_pad='7')
    item('local_chat_button').attrib.update(height='30',top='6')
    row=ET.SubElement(bottom,'layout_stack',name='PBDockRow',orientation='horizontal',
        left='0',top='80',height='62',width='1024',layout='topleft',follows='left|right|bottom',
        border_size='0',mouse_opaque='false',animate='false')
    row.append(native)
    native.attrib.update(width='1024',height='62',user_resize='false')
    bar=item('toolbar_bottom')
    bar.attrib.update({'button_display_mode':'icons_only','height':'62','pad_top':'5','pad_bottom':'5','pad_between':'3',
        'pad_left':'6','pad_right':'6','button_icon.desired_height':'52',
        'button_icon.button_width.min':'64','button_icon.button_width.max':'206',
        'button_icon.pad_left':'1','button_icon.pad_right':'1',
        'button_icon.image_top_pad':'0','button_icon.image_bottom_pad':'0',
        'button_icon.image_overlay_alignment':'center','button_icon.auto_resize':'true',
        'button_icon.image_unselected':'PBIdle','button_icon.image_selected':'PBSelected',
        'button_icon.image_overlay_color':'1 1 1 1','button_icon.image_color':'1 1 1 1'})
    # Keep the dock within the 1024-unit base canvas even before parent resizing.
    assert sum(badge(key,label).width//2+2 for key,label in zip(ORDER,LABELS))+9*3+12<=1024


def pad(root,de):
    def control(key,**values):
        el=root.find(f".//*[@name='{key}']")
        if el is None:
            raise ValueError(key)
        el.attrib.update({k:str(v) for k,v in values.items()})
        return el
    root.attrib.update(width='628',min_width='628',height='650',min_height='650',
                       positioning='specified',right='-16',top='30',save_rect='false')
    control('wardrobe_heading',width=245,left=67,font='SansSerifLarge').text='Kleiderschrank' if de else 'Wardrobe'
    control('wardrobe_search',left=306,right=-26,height=30,label='Outfit suchen' if de else 'Find outfit')
    tabs=control('inventory_tabs',width=596,tab_position='top',tab_height=32,tab_min_width=76,tab_max_width=106)
    labels=('Looks','Kleidung','Doppelte','Uploads','Fotos','Auswahl') if de else ('Looks','Clothing','Duplicates','Uploads','Photos','Selection')
    for pane,caption in zip(tabs.findall('panel'),labels):
        pane.attrib.update(width='588',label=caption,bg_opaque_color='0.14 0.085 0.18 0.97')
        for child in pane:
            if child.get('width')=='802':
                child.set('width','560')
            if child.tag=='button':
                child.set('image_unselected','PBTile')
    control('outfits_gallery',width=578,height=368)
    control('wear_outfit',left=12,top=378,width=266,height=36,image_unselected='PBPrimary')
    control('save_outfit',left=288,top=378,width=284,height=36)
    control('ai_mark_photo',left=12,top=419,width=266,height=26)
    control('ai_mark_text',left=288,top=419,width=284,height=26)
    control('outfit_hint',top=450,width=560,height=28).text=(
        'Rechtsklick auf ein Outfit, um das Vorschaubild zu ändern.' if de else 'Right-click an outfit to change its preview.')
    control('inventory_status',width=590)
    for name,left,width in [('scan_images',12,117),('preview_duplicate',133,99),
                            ('show_duplicate',236,150),('previous_page',390,88),('next_page',482,90),
                            ('open_upload',12,140),('choose_upload',158,241),('refresh_uploads',405,160),
                            ('upload_setup_hint',280,286),('ai_copy_text',268,300)]:
        control(name,left=left,width=width)
    for key,widths in [('duplicates_list',(187,273,72)),('uploads_list',(162,371)),('ai_photos',(535,))]:
        for col,width in zip(control(key).findall('column'),widths):
            col.set('width',str(width))
    for pane in tabs.findall('panel'):
        for c in pane:
            if c.get('width') and int(c.get('left','0'))+int(c.get('width'))>588:
                raise ValueError('Control overflow '+c.get('name','?'))


def stage29(source,out):
    def read(rel):
        return ET.parse(out/rel if (out/rel).exists() else source/rel).getroot()
    def save(rel,node):
        (out/rel).parent.mkdir(exist_ok=True,parents=True)
        ET.ElementTree(node).write(out/rel,encoding='utf-8',xml_declaration=True)
    maps={s+'/textures/textures.xml':read(s+'/textures/textures.xml') for s in (SKINS[0],SKINS[2])}
    for key,label in list(zip(ORDER,LABELS))+[('idle','')]:
        filename='pfotenblick/v29/'+key+'.png'
        img=badge(key,label) if label else Image.new('RGBA',(4,4),(255,255,255,1))
        for root in maps.values():
            if label:
                tex=root.find(f"texture[@name='PB25_Icon_{key}']")
                tex.set('file_name',filename)
            else:
                ET.SubElement(root,'texture',name='PBIdle',file_name=filename,preload='true')
        for skin in SKINS:
            dst=out/skin/'textures'/filename
            dst.parent.mkdir(exist_ok=True,parents=True)
            img.save(dst)
    for path,root in maps.items():
        save(path,root)
    for layout in (out/'skins').glob('*/toolbars.xml'):
        root=ET.parse(layout).getroot()
        for side in ('left_toolbar','right_toolbar'):
            for child in root.findall(side+'/command'):
                root.find(side).remove(child)
        save(layout.relative_to(out),root)
    path=XUI+'en/panel_toolbar_view.xml'
    root=read(path)
    dock(root)
    save(path,root)
    for lang in ('de','en'):
        rel=XUI+lang+'/floater_pfotenblick_inventory.xml'
        root=read(rel)
        pad(root,lang=='de')
        save(rel,root)
        rel=XUI+lang+'/menu_viewer.xml'
        root=read(rel)
        settings=root.find("menu[@name='PBSettings']")
        for i,(name,de,en) in enumerate([('ShowNavbarNavigationPanel','Navigationsleiste','Navigation bar'),
                                         ('ShowNavbarFavoritesPanel','Favoritenleiste','Favorites bar')]):
            item=ET.Element('menu_item_check',name='PB29'+name,label=de if lang=='de' else en)
            if lang=='en':
                ET.SubElement(item,'menu_item_check.on_check',function='CheckControl',parameter=name)
                ET.SubElement(item,'menu_item_check.on_click',function='ToggleControl',parameter=name)
            settings.insert(3+i,item)
        save(rel,root)
    rel=SKINS[2]+'/colors.xml'
    root=read(rel)
    for name,color in [('OutfitGalleryItemSelected','0.83 0.53 1 1'),('OutfitGalleryItemUnselected','0.39 0.27 0.47 1')]:
        c=root.find(f"color[@name='{name}']")
        if c is None:
            c=ET.SubElement(root,'color',name=name)
        c.set('value',color)
    save(rel,root)
