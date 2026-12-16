"""Generate both complete, resizable XUI variants of the wardrobe."""
from pathlib import Path
import xml.etree.ElementTree as ET

TEXT = {
    'en': {
        'title': 'Wardrobe & inventory', 'heading': 'Your wardrobe', 'search': 'Find clothes or outfits',
        'outfits': 'My outfits', 'clothes': 'Clothes & attachments', 'duplicates': 'Duplicate images', 'uploads': 'Upload folders',
        'wear': 'Wear outfit', 'save': 'Save current outfit ...',
        'outfit_hint': 'Select an outfit and click Wear outfit. Right-click a card to manage its preview photo.',
        'clothes_hint': 'Find individual clothes, hair, shoes and attachments. Right-click an item for its usual wear actions.',
        'all': 'Clothes & attachments', 'clothing': 'Clothes & body parts', 'attachments': 'Attachments & objects',
        'image_hint': 'Find inventory entries that use the same image. Different uploads of similar-looking pictures are not compared.',
        'scan': 'Check images', 'preview': 'Preview', 'reveal': 'Show in inventory', 'name': 'Image', 'folder': 'Folder', 'copies': 'Copies',
        'previous': 'Previous', 'next': 'Next', 'duplicate_initial': 'Click Check images to search your inventory.',
        'upload_hint': 'Choose where new uploads are stored. Select a row, then open its folder or choose another folder in your inventory.',
        'type': 'File type', 'destination': 'Upload folder', 'open_upload': 'Open folder', 'choose_upload': 'Use selected folder',
        'create_uploads': 'Set up upload folders', 'refresh': 'Refresh',
        'create_tip': 'Create or reuse Pfotenblick Uploads subfolders and use them for future uploads.',
        'choose_tip': 'Select exactly one folder in the normal Inventory window, then click here for the selected file type.',
        'ready': 'Outfits, clothing and uploads together in one place.', 'not_ready': 'Log in to open your wardrobe and inventory.',
        'my_inventory': 'My inventory', 'loading_images': 'Loading your inventory before checking images ...',
        'checking_images': 'Checking your images ...', 'no_duplicates': 'No images with multiple inventory entries found.',
        'duplicates_found': '[GROUPS] images with multiple entries; [ITEMS] entries in total.', 'page': 'Page [PAGE] of [PAGES]',
        'images': 'Images', 'sounds': 'Audio', 'animations': 'Animations', 'objects': 'Objects', 'materials': 'Materials',
        'folder_unavailable': 'Folder not available', 'choose_folder': 'Select exactly one folder in the normal Inventory window first.',
        'upload_saved': 'Upload folder selected. New uploads of this type will go there.',
        'loading_uploads': 'Loading your existing folders before setting up upload folders ...',
        'creating_uploads': 'Setting up your upload folders ...', 'uploads_created': 'Upload folders ready for future uploads.',
        'upload_failed': 'The upload folders could not all be prepared. Please refresh and try again.',
        'upload_initial': 'Your existing upload destinations are shown above.',
    },
    'de': {
        'title': 'Kleiderschrank & Inventar', 'heading': 'Dein Kleiderschrank', 'search': 'Kleidung oder Outfits suchen',
        'outfits': 'Meine Outfits', 'clothes': 'Kleidung & Anhänge', 'duplicates': 'Doppelte Bilder', 'uploads': 'Upload-Ordner',
        'wear': 'Outfit anziehen', 'save': 'Aktuelles Outfit speichern …',
        'outfit_hint': 'Wähle ein Outfit und klicke auf Anziehen. Per Rechtsklick auf die Karte kannst du sein Vorschaubild verwalten.',
        'clothes_hint': 'Finde einzelne Kleidungsstücke, Haare, Schuhe und Anhänge. Per Rechtsklick stehen dir die gewohnten Anzieh-Aktionen zur Verfügung.',
        'all': 'Kleidung & Anhänge', 'clothing': 'Kleidung & Körperteile', 'attachments': 'Anhänge & Objekte',
        'image_hint': 'Findet Inventareinträge mit derselben Bilddatei. Verschiedene Uploads ähnlich aussehender Bilder werden nicht verglichen.',
        'scan': 'Bilder prüfen', 'preview': 'Vorschau', 'reveal': 'Im Inventar zeigen', 'name': 'Bild', 'folder': 'Ordner', 'copies': 'Kopien',
        'previous': 'Zurück', 'next': 'Weiter', 'duplicate_initial': 'Klicke auf Bilder prüfen, um dein Inventar zu durchsuchen.',
        'upload_hint': 'Lege fest, wo neue Uploads landen. Wähle eine Zeile und öffne den Ordner oder markiere im Inventar einen anderen Ordner.',
        'type': 'Dateityp', 'destination': 'Upload-Ordner', 'open_upload': 'Ordner öffnen', 'choose_upload': 'Markierten Ordner nutzen',
        'create_uploads': 'Upload-Ordner einrichten', 'refresh': 'Aktualisieren',
        'create_tip': 'Legt Unterordner in Pfotenblick Uploads an oder nutzt vorhandene und speichert dort künftig neue Uploads.',
        'choose_tip': 'Markiere im normalen Inventar genau einen Ordner. Klicke dann hier, um ihn für den gewählten Dateityp zu nutzen.',
        'ready': 'Outfits, Kleidung und Uploads an einem Ort.', 'not_ready': 'Melde dich an, um Kleiderschrank und Inventar zu öffnen.',
        'my_inventory': 'Mein Inventar', 'loading_images': 'Dein Inventar wird vor der Bildprüfung geladen …',
        'checking_images': 'Deine Bilder werden geprüft …', 'no_duplicates': 'Keine Bilder mit mehreren Inventareinträgen gefunden.',
        'duplicates_found': '[GROUPS] Bilder mehrfach vorhanden · [ITEMS] Inventareinträge insgesamt.', 'page': 'Seite [PAGE] von [PAGES]',
        'images': 'Bilder', 'sounds': 'Audio', 'animations': 'Animationen', 'objects': 'Objekte', 'materials': 'Materialien',
        'folder_unavailable': 'Ordner nicht verfügbar', 'choose_folder': 'Markiere zuerst im normalen Inventar genau einen Ordner.',
        'upload_saved': 'Upload-Ordner gewählt. Neue Uploads dieses Dateityps landen künftig dort.',
        'loading_uploads': 'Deine vorhandenen Ordner werden vor dem Einrichten geladen …',
        'creating_uploads': 'Deine Upload-Ordner werden eingerichtet …', 'uploads_created': 'Die Ordner für künftige Uploads sind eingerichtet.',
        'upload_failed': 'Die Upload-Ordner konnten nicht vollständig vorbereitet werden. Bitte aktualisieren und erneut versuchen.',
        'upload_initial': 'Oben siehst du deine bisherigen Upload-Ziele.',
    },
}


def build(lang):
    t = TEXT[lang]
    root = ET.Element('floater', name='pfotenblick_inventory', title=t['title'], width='864', height='650',
                      min_width='864', min_height='650', can_resize='true', can_minimize='true', can_close='true',
                      save_rect='true', save_visibility='false', single_instance='true', reuse_instance='true',
                      layout='topleft', positioning='centered')
    for key in ('ready', 'not_ready', 'my_inventory', 'loading_images', 'checking_images', 'no_duplicates',
                'duplicates_found', 'page', 'images', 'sounds', 'animations', 'objects', 'materials',
                'folder_unavailable', 'choose_folder', 'upload_saved', 'loading_uploads', 'creating_uploads',
                'uploads_created', 'upload_failed'):
        ET.SubElement(root, 'floater.string', name=key).text = t[key]

    def text(parent, name, value, left, top, width, height=34, follows='left|top|right', **extra):
        node = ET.SubElement(parent, 'text', name=name, left=str(left), top=str(top), width=str(width),
                             height=str(height), follows=follows, layout='topleft', wrap='true', **extra)
        node.text = value
        return node

    def button(parent, name, label, left, top, width, **extra):
        return ET.SubElement(parent, 'button', name=name, label=label, left=str(left), top=str(top),
                             width=str(width), height='26', layout='topleft', follows='left|bottom', **extra)

    text(root, 'wardrobe_heading', t['heading'], 16, 32, 390, 27, 'left|top', font='SansSerifBig', font_style='BOLD')
    ET.SubElement(root, 'line_editor', name='wardrobe_search', label=t['search'], tool_tip=t['search'],
                  left='432', top='32', right='-16', height='26', layout='topleft', follows='left|top|right', max_length_chars='128')
    tabs = ET.SubElement(root, 'tab_container', name='inventory_tabs', left='16', top='75', width='832', height='510',
                         follows='all', layout='topleft', tab_position='top', tab_min_width='150')
    panels = {}
    for name in ('outfits', 'clothes', 'duplicates', 'uploads'):
        panels[name] = ET.SubElement(tabs, 'panel', name=name+'_tab', label=t[name], width='832', height='482',
                                    follows='all', layout='topleft', background_visible='false')
    p = panels['outfits']
    ET.SubElement(p, 'panel', name='outfits_gallery', attrib={'class': 'outfit_gallery'},
                  filename='panel_pfotenblick_outfit_gallery.xml', left='4', top='5', width='824', height='390',
                  follows='all', layout='topleft')
    button(p, 'wear_outfit', t['wear'], 12, 408, 180)
    button(p, 'save_outfit', t['save'], 204, 408, 260)
    text(p, 'outfit_hint', t['outfit_hint'], 12, 445, 802, 32, 'left|bottom|right')
    p = panels['clothes']
    text(p, 'clothes_hint', t['clothes_hint'], 12, 10, 802, 36)
    kind = ET.SubElement(p, 'combo_box', name='clothes_kind', left='12', top='52', width='300', height='26',
                         layout='topleft', follows='left|top')
    for value, key in (('all', 'all'), ('clothing', 'clothing'), ('attachments', 'attachments')):
        ET.SubElement(kind, 'combo_box.item', label=t[key], value=value)
    ET.SubElement(p, 'inventory_panel', name='clothes_inventory', left='12', top='90', width='802', height='380',
                  follows='all', layout='topleft', show_item_link_overlays='true', preinitialize_views='false',
                  sort_order_setting='InventorySortOrder', attrib={'start_folder.type': 'root_inv'})
    p = panels['duplicates']
    text(p, 'image_hint', t['image_hint'], 12, 10, 802, 38)
    table = ET.SubElement(p, 'scroll_list', name='duplicates_list', left='12', top='61', width='802', height='304',
                          follows='all', layout='topleft', multi_select='false', draw_heading='true', column_padding='8')
    for name, label, width in (('image_name', 'name', '270'), ('folder', 'folder', '438'), ('copies', 'copies', '70')):
        ET.SubElement(table, 'column', name=name, label=t[label], width=width)
    button(p, 'scan_images', t['scan'], 12, 377, 150)
    button(p, 'preview_duplicate', t['preview'], 174, 377, 120)
    button(p, 'show_duplicate', t['reveal'], 306, 377, 184)
    button(p, 'previous_page', t['previous'], 560, 377, 110)
    button(p, 'next_page', t['next'], 682, 377, 110)
    text(p, 'duplicate_status', t['duplicate_initial'], 12, 417, 802, 28, 'left|bottom|right')
    text(p, 'page_status', '', 12, 450, 802, 24, 'left|bottom|right')
    p = panels['uploads']
    text(p, 'upload_hint', t['upload_hint'], 12, 10, 802, 42)
    table = ET.SubElement(p, 'scroll_list', name='uploads_list', left='12', top='65', width='802', height='200',
                          follows='left|top|right', layout='topleft', multi_select='false', draw_heading='true', column_padding='8')
    ET.SubElement(table, 'column', name='upload_type', label=t['type'], width='180')
    ET.SubElement(table, 'column', name='upload_folder', label=t['destination'], width='594')
    button(p, 'open_upload', t['open_upload'], 12, 285, 160)
    button(p, 'choose_upload', t['choose_upload'], 184, 285, 236, tool_tip=t['choose_tip'])
    button(p, 'refresh_uploads', t['refresh'], 432, 285, 146)
    button(p, 'create_uploads', t['create_uploads'], 12, 338, 256, tool_tip=t['create_tip'])
    text(p, 'upload_setup_hint', t['create_tip'], 284, 333, 518, 44, 'left|bottom|right')
    text(p, 'upload_status', t['upload_initial'], 12, 407, 802, 60, 'left|bottom|right')
    text(root, 'inventory_status', t['ready'], 16, 606, 830, 26, 'left|bottom|right')
    ET.indent(root)
    return ET.tostring(root, encoding='utf-8', xml_declaration=True) + b'\n'


def main():
    here = Path(__file__).resolve().parent
    for lang in TEXT:
        (here / f'floater_pfotenblick_inventory_{lang}.xml').write_bytes(build(lang))


if __name__ == '__main__':
    main()
