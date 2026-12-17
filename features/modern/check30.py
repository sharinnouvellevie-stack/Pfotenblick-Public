"""Verify the shipped XUI bindings and texture resolution, independent of the builder."""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'smartbar'))

def one(root,name):
    matches=root.findall(f".//*[@name='{name}']")
    if len(matches)!=1:
        raise ValueError(f'{name}: expected one, got {len(matches)}')
    return matches[0]

def check(folder):
    skin=folder/'skins/default'
    xui=skin/'xui'
    def read(rel):
        return ET.parse(xui/(rel+'.xml')).getroot()
    header=read('en/panel_status_bar')
    main=read('en/main_view')
    for key in ('status_bar_container','menu_bar_holder'):
        assert one(main,key).get('height')==header.get('height')=='38'
    for key in ('pb_region','pb_money','pb_bell','pb_brand','pb_home','pb_star','TimeText','FPSText','time_and_media_bg','stream_toggle_btn','media_toggle_btn','volume_btn'):
        one(header,key)
    for key in ('pb_name','pb_wardrobe'):
        assert header.find(f".//*[@name='{key}']") is None
    for key in ('pb_ai','pb_homes'):
        b=one(header,key)
        assert b.tag=='button' and b.get('label') and b.get('follows')=='right|top'
    bar=read('en/panel_toolbar_view')
    chat=one(bar,'chat_bar_layout_panel')
    for k in ('pb_send','pb_voice','default_chat_bar','local_chat_button'):
        one(chat,k)
    assert one(one(bar,'PBDockRow'),'toolbar_bottom').get('button_display_mode')=='icons_only'
    from prepare_smartbar import ORDER
    actions=one(bar,'PBActionBar')
    assert one(bar,'PBDockRow').get('visible')=='false'
    assert [b.get('name') for b in actions.findall('button')]==['pb_action_'+k for k in ORDER]
    end=0
    for key in ORDER:
        b=one(actions,'pb_action_'+key)
        assert b.get('label') and b.get('tool_tip')
        if key=='stop_animations':
            assert b.get('image_unselected')=='PBStop32'
        else:
            assert b.get('image_overlay')=='PB31Glyph_'+key
        assert int(b.get('left'))>=end
        end=int(b.get('left'))+int(b.get('width'))
        assert end<=int(actions.get('width'))
    commands=ET.parse(folder/'app_settings/commands.xml').getroot()
    assert one(commands,'stop_animations').get('execute_function')=='Tools.StopAllAnimations'
    for lang in ('de','en'):
        panel=read(lang+'/floater_pfotenblick_inventory')
        assert one(panel,'inventory_tabs').get('hide_tabs')=='true'
        assert [x.get('name') for x in one(panel,'inventory_tabs').findall('panel')]==[
            'outfits_tab','clothes_tab','duplicates_tab','uploads_tab','ai_share_tab','ai_outfit_text_tab']
        for k in ('pb_looks','pb_clothes','pb_favorites','wear_outfit','pb_add','pb_undo','pb_lock',
                  'pb_duplicates','pb_uploads','pb_photos','pb_selection','save_outfit'):
            assert one(panel,k).tag=='button'
        one(panel,'pb_tools')
        for k in ('pb_duplicates','pb_uploads','pb_photos','pb_selection','save_outfit','ai_mark_photo','ai_mark_text'):
            assert one(panel,k).get('visible')=='false'
        tiles=read(lang+'/panel_pfotenblick_outfit_gallery')
        assert int(tiles.get('items_in_row'))==3
        assert int(tiles.get('height'))>=2*(int(tiles.get('row_panel_height'))+int(tiles.get('vertical_gap')))
        assert 3*int(tiles.get('item_width'))+2*int(tiles.get('horizontal_gap'))+20<=int(tiles.get('width'))
        preview=read(lang+'/floater_preview_texture')
        one(preview,'Keep')
        one(preview,'Discard')
    for path in (skin,folder/'skins/firestorm/themes/pfotenblick_neko'):
        atlas=ET.parse(path/'textures/textures.xml').getroot()
        for key in ORDER:
            cmd=one(commands,key)
            assert cmd.get('execute_function') and cmd.get('icon')=='PB25_Icon_'+key
            tile=one(atlas,'PB25_Icon_'+key)
            with Image.open(path/'textures'/tile.get('file_name')) as img:
                assert img.height==104 and img.getchannel('A').getbbox()
            if key=='stop_animations': continue
            glyph=one(atlas,'PB31Glyph_'+key)
            with Image.open(path/'textures'/glyph.get('file_name')) as img:
                assert img.size==(104,104) and img.getchannel('A').getbbox()
        for name in ['PBStop32','PBHeart','PBHeartOn','PBChosen','PBHome33','PBStar33','PBBell','PBPin','PBMic','PBSend','PBAction','PBGlass',
                     'PB25_Icon_stop_animations','PB25_Icon_pb_smartpad','PB25_Icon_preferences']:
            rel=one(atlas,name).get('file_name')
            assert rel.startswith('pfotenblick/v30/')
            with Image.open(path/'textures'/rel) as img:
                assert img.mode=='RGBA' and img.getbbox()
                if name=='PB25_Icon_stop_animations':
                    assert img.width>3*img.height and img.getpixel((90,25))[0]>155
    print('Reference layout bindings, 3x2 grid, native stop, group preview controls and texture atlases passed')

if __name__=='__main__': check(Path(sys.argv[1]))
