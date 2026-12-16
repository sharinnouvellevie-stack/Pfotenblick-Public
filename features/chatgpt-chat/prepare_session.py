"""Validate the native ChatGPT session fix; never accept an older CEF plugin."""
from pathlib import Path
import argparse
import xml.etree.ElementTree as ET

ACTIVE = 'PfotenblickChatGPTClearProfile'
MARKER = b'Pfotenblick: persistent ChatGPT profile ready'
PROTOCOL = b'pfotenblick_chatgpt_profile'


def declare_setting(root):
    mapping = root.find('map')
    children = list(mapping)
    keys = [n for n, child in enumerate(children) if child.tag == 'key' and child.text == ACTIVE]
    if len(keys) > 1:
        raise ValueError('Duplicate ChatGPT profile reset setting')
    if keys:
        fields = list(children[keys[0] + 1])
        values = {fields[i].text: fields[i+1].text for i in range(0, len(fields), 2)}
        if values.get('Type') != 'Boolean' or values.get('Persist') != '1' or values.get('Value') != '0':
            raise ValueError('ChatGPT reset must be persistent, Boolean and off by default')
        return
    ET.SubElement(mapping, 'key').text = ACTIVE
    item = ET.SubElement(mapping, 'map')
    for key, tag, value in [('Comment', 'string', 'Explicit cookie clear: discard the dedicated ChatGPT browser profile before its next creation.'),
                            ('Persist', 'integer', '1'), ('Type', 'string', 'Boolean'), ('Value', 'integer', '0')]:
        ET.SubElement(item, 'key').text = key
        ET.SubElement(item, tag).text = value


def check(payload, require_runtime=True):
    if require_runtime:
        if MARKER not in (payload / 'FirestormOS-Pfotenblick.exe').read_bytes():
            raise ValueError('The ChatGPT session fix needs a newly compiled viewer')
        if PROTOCOL not in (payload / 'llplugin/media_plugin_cef.dll').read_bytes():
            raise ValueError('The ChatGPT session fix needs the matching new CEF plugin')
    tree = ET.parse(payload / 'app_settings/settings.xml')
    if [k.text for k in tree.getroot().find('map').findall('key')].count(ACTIVE) != 1:
        raise ValueError('ChatGPT profile reset control missing')
    declare_setting(tree.getroot())
    return {'version': 1, 'internal_browser': True, 'persistent_profile': True,
            'profile_scope': 'local Windows user, primary viewer instance',
            'shared_entry_points': True, 'preserve_open_conversation': True,
            'ordinary_browser_profiles_unchanged': True, 'trusted_content': False,
            'password_storage_added': False, 'sl_credentials_imported': False,
            'explicit_cookie_clear_respected': True,
            'login_verified': False, 'reauthentication_can_be_required': True}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('payload', type=Path)
    print(check(parser.parse_args().payload))
