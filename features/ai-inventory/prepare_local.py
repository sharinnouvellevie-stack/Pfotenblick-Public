"""Verify the rebuilt local-file helper and its default wardrobe controls."""
import argparse
import json
from pathlib import Path
import xml.etree.ElementTree as ET


def check(payload):
    data = json.loads((payload / 'pfotenblick-ai/local-sharing.json').read_text(encoding='utf-8'))
    expected = {'version': 1, 'default_mode': 'local_file', 'auto_prepare': True,
                'requires_github': False, 'automatic_upload': False, 'max_images': 12,
                'small_list_format': 'txt', 'photo_or_large_list_format': 'zip',
                'individual_files_fallback': True, 'legacy_github_optional': False}
    if data != expected: raise ValueError('Unexpected local file sharing mode')
    for language in ('en', 'de'):
        root = ET.parse(payload / f'skins/default/xui/{language}/floater_pfotenblick_inventory.xml').getroot()
        panel = root.find("tab_container[@name='inventory_tabs']/panel[@name='ai_share_tab']")
        if panel is None: raise ValueError('Local ChatGPT file tab missing')
        main = panel.find("button[@name='ai_sync']")
        label = 'Datei für ChatGPT erstellen' if language == 'de' else 'Create file for ChatGPT'
        if main is None or main.get('label') != label: raise ValueError('Local file preparation entry missing')
        legacy = panel.find("button[@name='ai_open_chat']")
        if legacy is None or legacy.get('visible') != 'false' or legacy.get('tab_stop') != 'false':
            raise ValueError('The normal UI must not require a GitHub-published snapshot')
        if 'GitHub' in ''.join(panel.find("text[@name='ai_intro']").itertext()):
            raise ValueError('Normal file preparation must not require GitHub')
    return data


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('payload', type=Path)
    print(check(parser.parse_args().payload))
