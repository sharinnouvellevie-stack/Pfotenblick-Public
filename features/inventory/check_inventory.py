"""Validate the complete wardrobe UI and reject a package with an older viewer."""
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET
from apply_inventory import FLOATER, MENU, NATIVE_MARKER, stage_ui

REQUIRED = ('outfits_gallery', 'clothes_inventory', 'wardrobe_search', 'clothes_kind',
            'wear_outfit', 'save_outfit', 'scan_images', 'duplicates_list', 'show_duplicate',
            'preview_duplicate', 'previous_page', 'next_page', 'uploads_list', 'open_upload',
            'choose_upload', 'refresh_uploads', 'create_uploads')


def check(payload, *, require_runtime=True):
    if require_runtime and NATIVE_MARKER not in (payload / 'FirestormOS-Pfotenblick.exe').read_bytes():
        raise ValueError('Wardrobe requires its newly compiled native viewer')
    for lang in ('en', 'de'):
        xui = payload / f'skins/default/xui/{lang}'
        root = ET.parse(xui / 'floater_pfotenblick_inventory.xml').getroot()
        if root.get('name') != FLOATER or root.get('can_resize') != 'true':
            raise ValueError(f'Invalid wardrobe floater: {lang}')
        names = [n.get('name') for n in root.iter() if n.get('name')]
        for name in REQUIRED:
            if names.count(name) != 1:
                raise ValueError(f'Missing/ambiguous wardrobe control: {lang}: {name}')
        tabs = root.findall('tab_container/panel')
        names=[p.get('name') for p in tabs]
        expected=[v+'_tab' for v in ('outfits', 'clothes', 'duplicates', 'uploads')]
        allowed_extensions = ([], ['ai_share_tab'], ['ai_share_tab', 'ai_outfit_text_tab'])
        if names[:len(expected)] != expected or names[len(expected):] not in allowed_extensions:
            raise ValueError(f'Unexpected wardrobe tabs or order: {lang}: {names}')
        gallery = ET.parse(xui / 'panel_pfotenblick_outfit_gallery.xml').getroot()
        for name in ('gallery_scroll_panel', 'no_outfits_txt', 'avatar_complexity_label', 'OutfitcountText'):
            if not gallery.findall(f".//*[@name='{name}']"):
                raise ValueError(f'Native outfit-gallery control missing: {lang}: {name}')
        menu = ET.parse(xui / 'menu_viewer.xml').getroot()
        entries = menu.findall(f"menu[@name='Me']/menu_item_call[@name='{MENU}']")
        if len(entries) != 1 or entries[0].find('menu_item_call.on_click').get('parameter') != FLOATER:
            raise ValueError(f'Wardrobe entry point missing: {lang}')
    return {'version': 1, 'tabs': ['outfits', 'clothes', 'duplicate_images', 'upload_folders'],
            'native': True, 'outfit_previews': True, 'duplicate_match': 'same_image_asset',
            'duplicate_pages': 200, 'automatic_deletion': False, 'automatic_item_moves': False,
            'upload_types': 5, 'entry_point': 'Avatar menu'}


def stage(source, output):
    if NATIVE_MARKER not in (source / 'FirestormOS-Pfotenblick.exe').read_bytes():
        raise ValueError('An older viewer cannot be repackaged as the wardrobe release')
    stage_ui(source, output)
    return check(output, require_runtime=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('payload', type=Path)
    print(check(parser.parse_args().payload))
