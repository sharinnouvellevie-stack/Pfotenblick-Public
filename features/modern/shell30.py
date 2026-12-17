"""Pfotenblick reference shell. All controls are native viewer widgets."""
from pathlib import Path
import math
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw, ImageFont
from modern import SKINS, XUI, rounded
from prepare_smartbar import ORDER, icon
from shell29 import badge, LABELS

def node(root,name,**attrs):
    x=root.find(f".//*[@name='{name}']")
    if x is None:
        raise ValueError(f"{root.tag}: missing {name}")
    x.attrib.update({k:str(v) for k,v in attrs.items()})
    return x

def put(root,tag,key,x,y,w,h,**attrs):
    a=ET.SubElement(root,tag,name=key,left=str(x),top=str(y),width=str(w),height=str(h),layout='topleft')
    a.attrib.update(attrs)
    return a

def button(root,key,label,x,y,w,h,tip='',glyph='',follows='left|top'):
    b=put(root,'button',key,x,y,w,h,label=label,tool_tip=tip or label,
        image_unselected='PBIdle',image_selected='PBSelected',image_pressed='PBSelected',
        image_color='1 1 1 1',label_color='1 0.97 1 1',follows=follows)
    if glyph:
        b.attrib.update(image_overlay=glyph,image_overlay_alignment='center',image_overlay_color='1 1 1 1',
                        image_top_pad='4',image_bottom_pad='4')
    return b

def glyph(key):
    im=Image.new('RGBA',(192,192))
    d=ImageDraw.Draw(im)
    white='#fff6ff'
    def p(*args):
        return tuple(round(i*8) for i in args)
    def line(*points):
        d.line(p(*points),fill=white,width=13,joint='curve')
    if key in ['PBHeart','PBHeartOn']:
        points=[]
        for i in range(101):
            t=math.pi*i/50
            points.append(p(12+8.5*math.sin(t)**3,11-(13*math.cos(t)-5*math.cos(2*t)-2*math.cos(3*t)-math.cos(4*t))*.53))
        d.polygon(points,fill='#ef297c' if key=='PBHeartOn' else '#21112877')
        d.line(points,fill='#251122aa',width=22,joint='curve')
        d.line(points,fill=white,width=11,joint='curve')
    elif key=='PBChosen':
        d.ellipse(p(1,1,23,23),fill='#b951f1',outline=white,width=7)
        line(6,12,10,16,18,8)
    elif key=='PBHome33':
        line(1,11,12,2,23,11)
        line(4,9,4,22,10,22,10,15,14,15,14,22,20,22,20,9)
    elif key=='PBStar33':
        line(12,2,15,9,23,10,17,15,19,22,12,18,5,22,7,15,1,10,9,9,12,2)
    elif key=='PBBell':
        line(3,18,5,15,6,9,7,6,10,4,14,4,17,6,18,9,19,15,21,18,3,18)
        line(12,2,12,4)
        d.arc(p(9,17,15,22),0,180,white,13)
    elif key=='PBPin':
        d.arc(p(5,2,19,16),150,390,white,14)
        line(6,12,12,22,18,12)
        d.ellipse(p(10,7,14,11),fill=white)
    elif key=='PBSend':
        d.polygon(p(1,11,23,2,18,22,11,16,7,20,7,14,19,6,6,13),fill='#d481ff')
    elif key=='PBMic':
        d.rounded_rectangle(p(8.5,2,15.5,14),radius=28,outline=white,width=13)
        d.arc(p(5,4,19,18),0,180,white,13)
        line(12,18,12,22)
        line(8,22,16,22)
    elif key=='PBUndo':
        line(9,3,3,9,9,15)
        line(3,9,15,9)
        d.arc(p(9,9,21,21),270,450,white,13)
        line(15,21,9,21)
    elif key=='PBLock':
        d.rounded_rectangle(p(4,10,20,22),radius=16,outline=white,width=14)
        d.arc(p(7,2,17,13),180,360,white,14)
        line(7,7,7,10)
        line(17,7,17,10)
    elif key=='PBBubble':
        d.ellipse(p(1.5,3,22,18),outline=white,width=13)
        line(6,16,4,22,11,17.5)
    elif key=='PBTools':
        return icon('preferences')
    elif key=='PBLens':
        return icon('search')
    return im.resize((32,32),Image.Resampling.LANCZOS)

def wardrobe(root,de):
    root.attrib.update(title='SmartPad',height='690',min_height='600',width='552',min_width='552',
                       right='-12',top='14',can_resize='true',save_rect='false',positioning='specified')
    node(root,'smartpad_bar',visible='false')
    node(root,'smartpad_accent',visible='false')
    node(root,'PBWardrobePaw',visible='false')
    button(root,'pb_tools','',18,29,36,36,'Weitere Funktionen' if de else 'More tools','PBMark')
    node(root,'wardrobe_heading',left=59,top=34,width=243,height=32,font='SansSerifLarge')
    node(root,'wardrobe_search',left=26,top=73,right=-26,height=34,
        background_image='PBSearch',background_image_focused='PBSearchFocus',
        text_pad_left=38,text_color='1 0.98 1 1',text_tentative_color='0.88 0.78 0.9 1',bg_color='1 1 1 1')
    put(root,'icon','PBSearchMark',35,80,20,20,image_name='PBLens',mouse_opaque='false',follows='left|top')
    for i,(name,caption,tip) in enumerate([
        ('pb_duplicates','Doppelte','Doppelte Bilder'),('pb_uploads','Uploads','Upload-Ordner'),
        ('pb_photos','Fotos','Bildauswahl für ChatGPT'),('pb_selection','Text','Outfitliste für ChatGPT')]):
        button(root,name,caption,276+i*64,34,64,28,tip,follows='right|top').attrib.update(font='SansSerifSmall',visible='false')
    for i,(name,caption) in enumerate([('pb_looks','Looks'),('pb_clothes','Kleidung' if de else 'Clothes'),
                                       ('pb_favorites','Favoriten' if de else 'Favorites')]):
        b=button(root,name,caption,23+i*170,112,166,35)
        b.attrib.update(image_selected='PBUnderline',label_color_selected='0.96 0.67 1 1',font='SansSerifMedium')
    tabs=node(root,'inventory_tabs',width=526,left=13,top=152,height=502,hide_tabs='true',border='false')
    for panel in tabs.findall('panel'):
        panel.attrib.update(width='518',height='494',background_visible='false')
        if panel.get('name')=='outfits_tab': continue
        for c in panel:
            if not c.get('width'): continue
            left=int(c.get('left','0'))
            width=int(c.get('width'))
            if width==560:
                c.set('width','493')
            else:
                c.attrib.update(left=str(round(left*.89)),width=str(round(width*.89)))
            for col in c.findall('column'):
                if col.get('width'): col.set('width',str(round(int(col.get('width'))*.88)))
    looks=node(root,'outfits_tab')
    node(looks,'outfits_gallery',width=516,height=376,left=1,top=0)
    node(looks,'wear_outfit',left=7,top=380,width=246,height=40,image_unselected='PBAction',font='SansSerifMedium')
    button(looks,'pb_add','Hinzufügen' if de else 'Add',263,380,246,40,'Outfit ergänzen',follows='left|bottom').attrib.update(
        image_unselected='PBOutline',font='SansSerifMedium')
    for x,name,label,img,tip in [
        (7,'pb_undo','Rückgängig' if de else 'Undo','PBUndo','Zum vorherigen gespeicherten Outfit zurück. Nur verfügbar, wenn es unverändert war.'),
        (263,'pb_lock','Outfit sperren' if de else 'Lock outfit','PBLock','Anziehen, Hinzufügen und Rückgängig im SmartPad sperren oder freigeben')]:
        b=button(looks,name,label,x,424,246,34,tip,follows='left|bottom')
        b.attrib.update(image_overlay=img,image_overlay_alignment='left',image_overlay_color='1 1 1 1',
                        image_top_pad='7',image_bottom_pad='7',pad_left='24')
    node(looks,'pb_lock',label_selected='Entsperren' if de else 'Unlock')
    node(looks,'outfit_hint',visible='false',width=490)
    for name,x,w,label in [('save_outfit',7,162,'Outfit speichern'),('ai_mark_photo',175,162,'Foto merken'),('ai_mark_text',343,166,'Text merken')]:
        b=node(looks,name,left=x,top=462,visible='false',width=w,height=27,font='SansSerifSmall',image_unselected='PBIdle',follows='left|bottom')
        b.set('tool_tip',b.get('label',label))
        b.set('label',label if de else {'save_outfit':'Save outfit','ai_mark_photo':'Select photo','ai_mark_text':'Select text'}[name])
    node(root,'inventory_status',visible='false',top=655,height=28,width=508,left=22,font='SansSerifSmall')
    for panel in tabs.findall('panel'):
        for c in panel:
            if int(c.get('left',0))+int(c.get('width',0))>518:
                raise ValueError(c.get('name'))

def gallery(root):
    root.attrib.update(width='516',height='376',background_visible='false',
        items_in_row='3',item_width='150',item_height='175',horizontal_gap='16',vertical_gap='6',
        item_horizontal_gap='16',row_panel_width_factor='166',gallery_width_factor='167',row_panel_height='178')
    node(root,'gallery_scroll_panel',left=3,right=-3,top=0,height=376)
    bottom=node(root,'bottom_panel',visible='false',height=1,width=500,top=374)
    bottom.attrib.pop('top_pad',None)
    node(root,'dummy_icon',width=500)

def dock(root):
    panel=node(root,'chat_bar_layout_panel')
    panel.find('icon').set('visible','false')
    node(panel,'local_chat_button',width=36,label='',image_unselected='PBIdle',image_overlay='PBBubble',
         image_overlay_alignment='center',image_top_pad=3,image_bottom_pad=3,image_overlay_color='1 1 1 1')
    entry=node(panel,'default_chat_bar',left=46,right=-94,height=30,top=6,background_image='PBIdle',
               background_image_focused='PBIdle',background_image_disabled='PBIdle',
               text_color='1 0.96 1 1',label='Chat in der Nähe …')
    entry.attrib.pop('left_pad',None)
    for x,name,tip,glyph_id in [(372,'pb_voice','Mikrofon ein oder aus','PBMic'),(412,'pb_send','Nachricht senden','PBSend')]:
        button(panel,name,'',x,4,36,34,tip,glyph_id,'right|top').set('chrome','true')
    bar=node(root,'toolbar_bottom')
    bar.attrib.update({'button_icon.button_width.min':'82','button_icon.image_pressed':'PBSelected','button_icon.image_pressed_selected':'PBSelected',
        'button_icon.image_disabled':'PBIdle','button_icon.image_disabled_selected':'PBSelected',
        'button_icon.image_unselected':'PBIdle','button_panel.bg_opaque_image':'PBIdle'})
    row=node(root,'toolbar_panel')
    row.attrib.update(background_visible='true',background_opaque='true',bg_opaque_image='PBGlass',bg_opaque_image_overlay='1 1 1 1')
    node(root,'PBDockRow',left=6,width=1012)
    row.set('width','1012')
    # Preserve the command registry and account layout, but draw a distinct row.
    node(root,'PBDockRow',visible='false')
    actions=put(node(root,'bottom_toolbar_panel'),'panel','PBActionBar',6,80,1012,62,
        follows='left|right|bottom',background_visible='true',background_opaque='true',
        bg_opaque_image='PBGlass',bg_opaque_image_overlay='1 1 1 1',mouse_opaque='true')
    x=0
    for key,label in zip(ORDER,LABELS):
        width=202 if key=='stop_animations' else 90
        stop=key=='stop_animations'
        b=button(actions,'pb_action_'+key,label,x+1,5,width-2,52,label,
                 '' if stop else 'PB31Glyph_'+key)
        b.attrib.update(font='SansSerifSmall',pad_bottom='0' if stop else '-13',
                        use_ellipses='true',auto_resize='false')
        if stop:
            b.attrib.update(image_unselected='PBStop32',image_selected='PBStop32')
        b.attrib.update(image_top_pad='0',image_bottom_pad='0',chrome='true',
                        image_overlay_selected_color='1 1 1 1',image_overlay_disabled_color='1 1 1 0.6')
        x+=width

def status(root):
    root.attrib.update(height='38',top='0',bg_opaque_image='PBTop',bg_opaque_image_overlay='1 1 1 1',
                       background_visible='true',background_opaque='true')
    put(root,'icon','pb_brand',13,4,30,30,image_name='PBMark',mouse_opaque='false',follows='left|top')
    node(root,'time_and_media_bg',background_visible='false',top=10,width=279)
    node(root,'FPSText',width=74)
    button(root,'pb_home','',460,3,36,32,'Nach Hause teleportieren','PBHome33','right|top')
    button(root,'pb_star','',320,3,34,32,'Landmarke erstellen oder öffnen','PBStar33','right|top')
    for key,label,x,w,tip in [
        ('pb_ai','ChatGPT',360,88,'ChatGPT öffnen'),
        ('pb_homes','3 Zuhause',500,94,'Drei gespeicherte Zuhause öffnen')]:
        b=button(root,key,label,x,3,w,32,tip,'','right|top')
        if key=='pb_ai': b.set('image_unselected','PBAction')
    region=button(root,'pb_region','',100,3,220,32,'Ortsinformationen',follows='right|top')
    region.attrib.update(image_unselected='PBSearch',image_overlay='PBPin',image_overlay_alignment='left',image_top_pad='7',image_bottom_pad='7',
                         image_overlay_color='1 1 1 1',use_ellipses='true',halign='left')
    button(root,'pb_money','',849,3,99,32,'L$ kaufen',follows='right|top')
    button(root,'pb_bell','',953,3,41,32,'Benachrichtigungen','PBBell','right|top')

def stage30(source,out):
    def read(rel):
        return ET.parse(out/rel if (out/rel).is_file() else source/rel).getroot()
    def save(rel,root):
        (out/rel).parent.mkdir(parents=True,exist_ok=True)
        ET.ElementTree(root).write(out/rel,encoding='utf-8',xml_declaration=True)
    maps={s+'/textures/textures.xml':read(s+'/textures/textures.xml') for s in (SKINS[0],SKINS[2])}
    def asset(name,im,cap=0):
        filename='pfotenblick/v30/'+name+'.png'
        for root in maps.values():
            item=root.find(f"texture[@name='{name}']")
            if item is None: item=ET.SubElement(root,'texture')
            item.attrib.clear()
            item.attrib.update(name=name,file_name=filename,preload='true')
            if cap:
                item.attrib.update({'scale.left':str(cap),'scale.bottom':str(cap),
                                    'scale.right':str(im.width-cap),'scale.top':str(im.height-cap)})
        for skin in SKINS:
            dst=out/skin/'textures'/filename
            dst.parent.mkdir(parents=True,exist_ok=True)
            im.save(dst)
    for key in ('PBHeart','PBHeartOn','PBChosen','PBHome33','PBStar33','PBBell','PBPin','PBSend','PBMic','PBUndo','PBLock','PBBubble','PBLens'):
        asset(key,glyph(key))
    for k,color,border,r in [('PBGlass','#231424ec','#ab78aabc',13),('PBTop','#29192cf7','#7e597ce0',6),
            ('PBSearch','#583e596e','#d1a2c696',14),('PBSearchFocus','#553656cc','#da87ff',14),
            ('PBOutline','#38203b8f','#cd87ef',8),('PBAction','#b855ed','#e6afff',8),
            ('PBSelected','#713470ce','#d97fff80',8)]:
        asset(k,rounded(color,border,r),r)
    asset('PBStop32',rounded('#c81562','#ff86bf',14),14)
    asset('PBRule',Image.new('RGBA',(4,4),'#d9b8de77'))
    line=Image.new('RGBA',(64,32))
    ImageDraw.Draw(line).rounded_rectangle((2,29,61,31),radius=1,fill='#ec8bff')
    asset('PBUnderline',line,5)
    for key,label in zip(ORDER,LABELS):
        # Native labels remain readable even if a glyph fails to load.
        if key!='stop_animations':
            tile=Image.new('RGBA',(104,104))
            tile.alpha_composite(icon(key).resize((48,48),Image.Resampling.LANCZOS),(28,5))
            asset('PB31Glyph_'+key,tile)
        im=badge(key,label)
        if key=='preferences':
            im=Image.new('RGBA',(124,104))
            im.alpha_composite(icon(key).resize((60,60),Image.Resampling.LANCZOS),(32,22))
        if key in ['stop_animations','preferences']:
            ImageDraw.Draw(im).line((1,22,1,82),width=2,fill='#dec4e277')
        asset('PB25_Icon_'+key,im)
    for rel,root in maps.items(): save(rel,root)
    for name,fn in [('panel_toolbar_view',dock),('panel_status_bar',status)]:
        rel=XUI+'en/'+name+'.xml'
        root=read(rel)
        fn(root)
        save(rel,root)
    rel=XUI+'de/panel_toolbar_view.xml'
    root=read(rel)
    node(root,'local_chat_button',label='',width=36)
    stack=node(root,'chat_bar_stack')
    for old in stack.findall("layout_panel[@name='toolbar_panel']"): stack.remove(old)
    save(rel,root)
    rel=XUI+'en/main_view.xml'
    root=read(rel)
    for name in ('status_bar_container','menu_bar_holder'):
        node(root,name,height=38)
    save(rel,root)
    for lang in ('de','en'):
        for name,fn in [('floater_pfotenblick_inventory',lambda r:wardrobe(r,lang=='de')),
                         ('panel_pfotenblick_outfit_gallery',gallery)]:
            rel=XUI+lang+'/'+name+'.xml'
            root=read(rel)
            fn(root)
            save(rel,root)
        rel=XUI+lang+'/floater_preview_texture.xml'
        root=read(rel)
        node(root,'Keep',label='Behalten' if lang=='de' else 'Keep',image_unselected='PBAction')
        node(root,'Discard',label='Verwerfen' if lang=='de' else 'Discard',tool_tip='In den Papierkorb verschieben' if lang=='de' else 'Move to trash')
        save(rel,root)
    rel=XUI+'en/panel_outfit_gallery_item.xml'
    root=read(rel)
    node(root,'outfit_name',width=146,height=16,halign='center',font='SansSerifSmall')
    node(root,'outfit_worn_text',top=14,height=11,width=146,halign='center',font='SansSerifSmall')
    save(rel,root)
    rel=SKINS[2]+'/colors.xml'
    root=read(rel)
    for name,value in [('MenuBarBgColor','0.16 0.095 0.17 0.96'),('OutfitGalleryItemSelected','0.89 0.5 1 1')]:
        node(root,name,value=value)
    save(rel,root)
