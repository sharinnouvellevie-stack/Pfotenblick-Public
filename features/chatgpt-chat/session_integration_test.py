"""Compose and export the exact native routing, lifecycle and profile protocol."""
from pathlib import Path
import argparse
import hashlib
import shutil
import tempfile
import xml.etree.ElementTree as ET
from apply_session import apply, SOURCES, HEADER
from prepare_session import ACTIVE, MARKER, PROTOCOL, check


def method(text, signature):
    begin = text.index(signature)
    return text[begin:text.index('\n}', begin) + 2]


def integration(source):
    with tempfile.TemporaryDirectory() as temporary:
        fixture = Path(temporary)
        names = [*SOURCES, 'indra/newview/app_settings/settings.xml']
        for name in names:
            target = fixture / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name, target)
        originals = {name: (fixture / name).read_text(encoding='utf-8') for name in names}
        apply(fixture)
        paths = [fixture / name for name in names]
        paths += [fixture / folder / HEADER for folder in ('indra/newview', 'indra/media_plugins/cef')]
        hashes = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
        for _ in range(3):
            apply(fixture)
            assert hashes == {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
        texts = {name: (fixture / name).read_text(encoding='utf-8') for name in SOURCES}
        web = texts['indra/newview/llweb.cpp']
        floater = texts['indra/newview/llfloaterwebcontent.cpp']
        media = texts['indra/newview/llviewermedia.cpp']
        plugin = texts['indra/media_plugins/cef/media_plugin_cef.cpp']
        assert 'p.window_class(pfotenblick::ChatGPTTarget).trusted_content(false).clean_browser(false);' in web
        assert web.index('LLFloaterReg::showInstance(pfotenblick::ChatGPTTarget, p)') < web.index('LLFloaterMarketplace::isMarketplaceURL(url)')
        assert texts['indra/newview/llviewerfloaterreg.cpp'].count('LLFloaterReg::add("pfotenblick_chatgpt"') == 1
        assert '&& !pfotenblick_chatgpt &&' in media
        assert 'if (!isPfotenblickChatGPTMedia(this, mTarget)) media_source->injectOpenIDCookie();' in media
        assert 'pfotenblick_chatgpt = isPfotenblickChatGPTMedia(owner, target)' in media
        assert 'pfotenblick_remember_chatgpt = pfotenblick_chatgpt &&' in media
        assert 'LL_PATH_USER_SETTINGS, pfotenblick::ChatGPTProfileDirectory' in media
        assert 'isSecondInstance()' in media
        assert 'message.setValueBoolean("pfotenblick_chatgpt_profile", pfotenblick_chatgpt_profile);' in texts['indra/llplugin/llpluginclassmedia.cpp']
        assert 'message_in.getValueBoolean("pfotenblick_chatgpt_profile")' in plugin
        # Existing site-isolation, TLS and cookie preferences remain unchanged.
        for line in ('settings.disable_web_security = false;', 'settings.file_access_from_file_urls = false;'):
            assert plugin.count(line) == originals['indra/media_plugins/cef/media_plugin_cef.cpp'].count(line) == 1
        for line in ('media_source->cookies_enabled( cookies_enabled || clean_browser);',
                     'media_source->setWebSecurityDisabled(clean_browser);',
                     'media_source->setFileAccessFromFileUrlsEnabled(file_access_from_file_urls || clean_browser);'):
            assert media.count(line) == originals['indra/newview/llviewermedia.cpp'].count(line) == 1
        initial = ET.fromstring(originals['indra/newview/app_settings/settings.xml'])
        actual = ET.parse(fixture / 'indra/newview/app_settings/settings.xml').getroot()
        mapping = actual.find('map');children = list(mapping)
        index = [i for i,c in enumerate(children) if c.tag == 'key' and c.text == ACTIVE][0]
        mapping.remove(children[index]);mapping.remove(children[index+1])
        # Accept a source tree already integrated by the production patcher.
        initial_map = initial.find('map');initial_children = list(initial_map)
        for i,c in enumerate(initial_children):
            if c.tag == 'key' and c.text == ACTIVE:
                initial_map.remove(c);initial_map.remove(initial_children[i+1])
        canon = lambda root: ET.canonicalize(ET.tostring(root, encoding='unicode'))
        assert canon(initial) == canon(actual), 'Other preferences changed'
        payload = fixture / 'indra/newview'
        # Fixture markers prove that either old component is rejected.
        viewer = payload / 'FirestormOS-Pfotenblick.exe'
        dll = payload / 'llplugin/media_plugin_cef.dll';dll.parent.mkdir(exist_ok=True)
        for viewer_bytes, plugin_bytes in ((b'old', PROTOCOL), (MARKER, b'old')):
            viewer.write_bytes(viewer_bytes);dll.write_bytes(plugin_bytes)
            try: check(payload)
            except ValueError: pass
            else: raise AssertionError('Old viewer or CEF plugin accepted')
        viewer.write_bytes(MARKER);dll.write_bytes(PROTOCOL)
        print(check(payload))
        generated = Path(__file__).resolve().parent / 'generated';generated.mkdir(exist_ok=True)
        exported = {
            'session_web.inc': method(web, 'void LLWeb::loadURLInternal('),
            'session_open.inc': method(floater, 'void LLFloaterWebContent::onOpen('),
            'session_close.inc': method(floater, 'void LLFloaterWebContent::onClose('),
            'session_send.inc': method(texts['indra/llplugin/llpluginclassmedia.cpp'], 'void LLPluginClassMedia::setUserDataPath('),
            'session_owner.inc': method(media, 'static bool isPfotenblickChatGPTMedia('),
        }
        begin = plugin.index('                // Only the dedicated ChatGPT owner')
        stop = plugin.index('                    path_separator, static_cast<std::uint64_t>(profile_process_id));', begin) + len('                    path_separator, static_cast<std::uint64_t>(profile_process_id));')
        exported['session_receive.inc'] = plugin[begin:stop]
        begin = media.index('            if (pfotenblick_remember_chatgpt)')
        stop = media.index('                                         pfotenblick_remember_chatgpt);', begin) + len('                                         pfotenblick_remember_chatgpt);')
        exported['session_profile.inc'] = media[begin:stop]
        for filename, code in exported.items():
            (generated / filename).write_text(code, encoding='utf-8')
        print('ChatGPT session integration passed: four stable applications, unchanged existing settings/security, both components required. Actual C++ methods exported.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    integration(parser.parse_args().source.resolve())
