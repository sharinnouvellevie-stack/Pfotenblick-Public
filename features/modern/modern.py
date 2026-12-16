"""Responsive Pfotenblick shell using the viewer's live controls and menu actions."""
from collections import Counter
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw
from branding import paw

SKINS = ('skins/default','skins/firestorm','skins/firestorm/themes/pfotenblick_neko')
XUI = 'skins/default/xui/'
PRIMARY = {
    'object': ('Object Touch','Object Sit','Object Stand Up','Open','Edit...','Zoom In',
               'Pie Object Take','Take Multiple','Pay...','Buy...','Remove'),
    'avatar_self': ('Sit Down Here','Stand Up','AppearanceSubmenu','Take Off >','CommunitySubmenu'),
    'attachment_self': ('Attachment Object Touch','Detach','Edit...','Show original',
                        'Sit Down Here','Stand Up','Stop Animating My Avatar','Take Off >'),
    'avatar_other': ('Profile...','Send IM...','Add Friend','Call','Invite...','Zoom In','Pay...','Remove'),
    'attachment_other': ('Profile...','Send IM...','Add Friend','Call','Invite...','Zoom In','Pay...','Annoyance'),
}


def menu(root, kind, de):
    def bindings():
        return Counter((n.tag,n.get('name'),n.get('function'),n.get('parameter'))
                       for n in root.iter() if n.get('function'))
    before = bindings()
    children = list(root)
    root[:] = []
    for key in PRIMARY[kind]:
        for node in list(children):
            if node.get('name') == key:
                children.remove(node)
                root.append(node)
    more = ET.Element('context_menu',name='PBMore_'+kind,label='Weitere Aktionen' if de else 'More actions')
    for node in children:
        if node.tag.endswith('separator') and not node.get('name'):
            if not len(more) or more[-1].tag.endswith('separator'):
                continue
        more.append(node)
    while len(more) and more[-1].tag.endswith('separator') and not more[-1].get('name'):
        more.remove(more[-1])
    if len(more):
        if not de:
            ET.SubElement(root,'menu_item_separator')
        root.append(more)
    if bindings()!=before:
        raise ValueError('Changed native callbacks: '+kind)
    if kind=='avatar_self':
        stop=ET.Element('menu_item_call',name='PBDirectStop',
                        label='Animationen stoppen' if de else 'Stop animations')
        if not de:
            ET.SubElement(stop,'menu_item_call.on_click',function='Tools.StopAllAnimations',parameter='stop')
            stop.set('enabled_color','1 0.49 0.74 1')
        root.insert(0,stop)


def rounded(fill, border, radius):
    image=Image.new('RGBA',(256,128))
    d=ImageDraw.Draw(image)
    d.rounded_rectangle((1,1,254,126),radius=radius*4,fill=fill,outline=border,width=4)
    return image.resize((64,32),Image.Resampling.LANCZOS)


def stage(source,out):
    def read(rel):
        return ET.parse(out/rel if (out/rel).is_file() else source/rel).getroot()
    def save(rel,node):
        path=out/rel
        path.parent.mkdir(parents=True,exist_ok=True)
        ET.ElementTree(node).write(path,encoding='utf-8',xml_declaration=True)
    def named(node,key):
        match=node.find(f".//*[@name='{key}']")
        if match is None:
            raise ValueError('Missing control '+key)
        return match

    maps={s+'/textures/textures.xml':read(s+'/textures/textures.xml') for s in (SKINS[0],SKINS[2])}
    def texture(name,img,cap=0):
        filename='pfotenblick/v28/'+name+'.png'
        for root in maps.values():
            item=root.find(f"texture[@name='{name}']")
            if item is None:
                item=ET.SubElement(root,'texture',name=name)
            item.attrib.clear()
            item.attrib.update(name=name,file_name=filename,preload='true')
            if cap:
                item.attrib.update({'scale.left':str(cap),'scale.bottom':str(cap),
                                    'scale.right':str(img.width-cap),'scale.top':str(img.height-cap)})
        for skin in SKINS:
            dest=out/skin/'textures'/filename
            dest.parent.mkdir(parents=True,exist_ok=True)
            img.save(dest)
    texture('PBMark',paw(64))
    for name,color,edge,r in [
        ('PBGlass','#211629ec','#bf8adb99',12),('PBTile','#483252e9','#ac87c255',8),
        ('PBPrimary','#8544bf','#deacff',9),('PBSelected','#713f94','#d6a1fb',8),
        ('Window_Foreground','#281b32f7','#be87d9aa',10),
        ('Window_Background','#1c1426ed','#986fad80',10),
        ('PushButton_Off','#493757','#a382bc88',6),
        ('PushButton_Press','#663687','#d699f9',6),
        ('PushButton_Selected','#714190','#d99fff',6),
        ('PushButton_Selected_Press','#602d80','#dfacff',6),
        ('PBTrack','#463052','#966aaa',5),('PBFill','#ce86ff','#efd4ff',5)]:
        texture(name,rounded(color,edge,r),r)
    for path,root in maps.items():
        save(path,root)
    colors=SKINS[2]+'/colors.xml'
    root=read(colors)
    for name,color in {
        'MenuPopupBgColor':'0.125 0.08 0.17 0.97','ButtonImageColor':'1 1 1 1',
        'ButtonLabelColor':'1 0.97 1 1','ButtonLabelSelectedColor':'1 1 1 1',
        'MenuItemEnabledColor':'0.98 0.94 1 1','MenuItemHighlightBgColor':'0.44 0.24 0.57 1',
        'LoginProgressBoxTextColor':'1 0.97 1 1','ChatHistoryBgColor':'0.09 0.055 0.13 0.94',
        'IMHistoryBgColor':'0.09 0.055 0.13 0.94','FloaterFocusBorderColor':'0.74 0.49 0.94 1'
    }.items():
        c=root.find(f"color[@name='{name}']")
        if c is None:
            c=ET.SubElement(root,'color',name=name)
        c.attrib.update(value=color)
    save(colors,root)

    progress=XUI+'en/panel_progress.xml'
    root=read(progress)
    named(root,'panel4').find('icon').attrib.update(image_name='PBGlass',color='1 1 1 1')
    login=named(root,'panel_login')
    title=named(login,'title_text')
    title.attrib.update(left='105',top='12',height='27')
    text=named(login,'progress_text')
    text.attrib.update(height='30',top_pad='3')
    login.insert(0,ET.Element('icon',name='PBProgressPaw',image_name='PBMark',
        left='45',top='13',width='46',height='46',layout='topleft',mouse_opaque='false'))
    named(login,'login_progress_bar').attrib.update(height='12',top_pad='6',
        image_bar='PBTrack',image_fill='PBFill',color_bg='1 1 1 1',color_bar='1 1 1 1')
    save(progress,root)

    toolbar=XUI+'en/panel_toolbar_view.xml'
    root=read(toolbar)
    dock=named(root,'toolbar_bottom')
    dock.attrib.update({'button_panel.bg_opaque_image':'PBGlass','button_panel.bg_opaque_image_overlay':'1 1 1 1',
        'button_icon.image_unselected':'PBTile','button_icon.image_color':'1 1 1 1',
        'button_icon.image_selected':'PBSelected','button_icon.image_overlay_color':'1 1 1 1',
        'button_icon.desired_height':'36','button_icon.button_width.min':'44',
        'pad_between':'3','pad_top':'4','pad_bottom':'4','pad_left':'7','pad_right':'7'})
    chat=named(root,'chat_bar_layout_panel')
    chat.attrib.update(bg_opaque_image='PBGlass',bg_opaque_image_overlay='1 1 1 1',height='40')
    named(chat,'local_chat_button').attrib.update(top='5',left='6',height='30',image_unselected='PBSelected')
    named(chat,'default_chat_bar').attrib.update(height='28',top='6',right='-16')
    chat.find('icon').set('top','7')
    # Preserve the native resizable chat panel, focus, history, stand/fly and voice controls.
    save(toolbar,root)

    for lang in ('de','en'):
        for kind in PRIMARY:
            rel=XUI+lang+'/menu_'+kind+'.xml'
            root=read(rel)
            menu(root,kind,lang=='de')
            save(rel,root)
        rel=XUI+lang+'/floater_pfotenblick_inventory.xml'
        root=read(rel)
        root.set('title','Pfotenblick   /   SmartPad')
        for name,img in [('smartpad_frame','PBGlass'),('smartpad_bar','PBTile')]:
            named(root,name).attrib.update(bg_opaque_image=img,bg_opaque_image_overlay='1 1 1 1')
        named(root,'smartpad_accent').set('bg_opaque_color','0.78 0.48 1 1')
        heading=named(root,'wardrobe_heading')
        heading.attrib.update(left='70',width='426',text_color='1 0.96 1 1')
        heading.text='SmartPad   ·   Kleiderschrank' if lang=='de' else 'SmartPad   ·   Wardrobe'
        root.insert(list(root).index(heading),ET.Element('icon',name='PBWardrobePaw',
                    image_name='PBMark',layout='topleft',top='34',left='30',height='28',width='28',
                    follows='left|top',mouse_opaque='false'))
        named(root,'outfits_tab').set('label','Looks')
        named(root,'wear_outfit').attrib.update(image_unselected='PBPrimary',image_color='1 1 1 1',
                                                 label='Anziehen' if lang=='de' else 'Wear')
        named(root,'save_outfit').attrib.update(image_unselected='PBTile',image_color='1 1 1 1')
        save(rel,root)

    settings='app_settings/settings.xml'
    root=read(settings)
    children=list(root.find('map'))
    key=next(i for i,e in enumerate(children) if e.tag=='key' and e.text=='UsePieMenu')
    fields=list(children[key+1])
    val=next(i for i,e in enumerate(fields) if e.tag=='key' and e.text=='Value')
    fields[val+1].text='0'
    save(settings,root)
