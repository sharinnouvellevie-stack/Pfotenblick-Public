"""Give only the dedicated ChatGPT window a persistent, untrusted CEF profile."""
from pathlib import Path
import shutil
from prepare_session import declare_setting
import xml.etree.ElementTree as ET

HEADER = 'chatgpt_session_policy.h'
SOURCES = ('indra/newview/llweb.cpp', 'indra/newview/llfloaterwebcontent.cpp',
           'indra/newview/llviewerfloaterreg.cpp', 'indra/newview/llviewermedia.cpp',
           'indra/llplugin/llpluginclassmedia.h', 'indra/llplugin/llpluginclassmedia.cpp',
           'indra/media_plugins/cef/media_plugin_cef.cpp')


def once(path, before, after):
    text = path.read_text(encoding='utf-8')
    if after in text:
        return
    if text.count(before) != 1:
        raise ValueError(f'ChatGPT session integration anchor changed: {path.name}: {before[:80]}')
    path.write_text(text.replace(before, after), encoding='utf-8')


def apply(source):
    here = Path(__file__).resolve().parent
    for folder in ('indra/newview', 'indra/media_plugins/cef'):
        shutil.copyfile(here / 'session_policy.h', source / folder / HEADER)
    for filename, anchor in (
            ('indra/newview/llweb.cpp', '#include "llweb.h"'),
            ('indra/newview/llfloaterwebcontent.cpp', '#include "llfloaterwebcontent.h"'),
            ('indra/newview/llviewermedia.cpp', '#include "llviewermedia.h"'),
            ('indra/media_plugins/cef/media_plugin_cef.cpp', '#include "media_plugin_base.h"')):
        once(source / filename, anchor, anchor + '\n#include "' + HEADER + '"')
    web = source / 'indra/newview/llweb.cpp'
    anchor = '    p.url(url).target(target).id(uuid).dev_mode(dev_mode);'
    once(web, anchor, '''    // Pfotenblick: both ChatGPT entry points use the same isolated window.
    const bool chatgpt = pfotenblick::isChatGPTOpen(url, target);
    p.url(url).target(chatgpt ? pfotenblick::ChatGPTTarget : target).id(uuid).dev_mode(dev_mode);
    if (chatgpt)
    {
        p.window_class(pfotenblick::ChatGPTTarget).trusted_content(false).clean_browser(false);
        LLFloaterReg::showInstance(pfotenblick::ChatGPTTarget, p);
        return;
    }''')
    registry = source / 'indra/newview/llviewerfloaterreg.cpp'
    anchor = '    LLFloaterReg::add("web_content", "floater_web_content.xml", (LLFloaterBuildFunc)&LLFloaterWebContent::create);'
    once(registry, anchor, anchor + '\n    LLFloaterReg::add("pfotenblick_chatgpt", "floater_web_content.xml", (LLFloaterBuildFunc)&LLFloaterWebContent::create);')
    floater = source / 'indra/newview/llfloaterwebcontent.cpp'
    anchor = '    mWebBrowser->setTrustedContent(params.trusted_content);'
    once(floater, anchor, '''    const bool pfotenblick_chatgpt_window = getInstanceName() == pfotenblick::ChatGPTTarget;
    if (pfotenblick_chatgpt_window)
    {
        // Class identity comes from the native registry. URL parameters must
        // never turn this saved browser into trusted content or a clean browser.
        params.window_class(pfotenblick::ChatGPTTarget).target(pfotenblick::ChatGPTTarget)
            .trusted_content(false).clean_browser(false).url(pfotenblick::ChatGPTURL);
    }
''' + anchor)
    anchor = '    // tell the browser instance to load the specified URL\n    open_media(params);'
    once(floater, anchor, '''    // Reopening ChatGPT keeps the current conversation and draft. An explicit
    // cookie clear reloads the page; the next process start resets its profile.
    if (pfotenblick_chatgpt_window && !mCurrentURL.empty() &&
        !gSavedSettings.getBOOL(pfotenblick::ChatGPTClearProfile))
        return;

''' + anchor)
    anchor = 'void LLFloaterWebContent::onClose(bool app_quitting)\n{'
    once(floater, anchor, anchor + '''
    if (!app_quitting && getInstanceName() == pfotenblick::ChatGPTTarget)
    {
        // Keep exactly one CEF owner of the saved profile. Ordinary browsers
        // still close normally; the ChatGPT instance is destroyed on shutdown.
        setVisible(false);
        return;
    }
''')
    media = source / 'indra/newview/llviewermedia.cpp'
    anchor = '/*static*/\nLLPluginClassMedia* LLViewerMediaImpl::newSourceFromMediaType('
    once(media, anchor, '''// A web page can choose a target name. The saved profile additionally needs
// the native ChatGPT floater's actual media owner, not merely that name.
static bool isPfotenblickChatGPTMedia(LLPluginClassMediaOwner* owner, const std::string& target)
{
    if (!pfotenblick::isChatGPTTarget(target)) return false;
    LLSD key;
    key["target"] = pfotenblick::ChatGPTTarget;
    LLFloater* floater = LLFloaterReg::findInstance(pfotenblick::ChatGPTTarget, key);
    LLMediaCtrl* browser = floater ? floater->findChild<LLMediaCtrl>("webbrowser") : nullptr;
    auto* media = dynamic_cast<LLViewerMediaImpl*>(owner);
    return media && browser && browser->getTextureID() == media->getMediaTextureID();
}

''' + anchor)
    anchor = '''    if ((plugin_basename == "media_plugin_cef") &&
        !gSavedSettings.getBOOL("PluginAttachDebuggerToPlugins") && !clean_browser)'''
    once(media, anchor, '''    const bool pfotenblick_chatgpt = isPfotenblickChatGPTMedia(owner, target);
    const bool pfotenblick_remember_chatgpt = pfotenblick_chatgpt && pfotenblick::rememberChatGPT(
        target, plugin_basename, clean_browser, LLAppViewer::instance()->isSecondInstance());
    // Never inherit a spare browser's temporary profile or browsing state.
    if ((plugin_basename == "media_plugin_cef") && !pfotenblick_chatgpt &&
        !gSavedSettings.getBOOL("PluginAttachDebuggerToPlugins") && !clean_browser)''')
    anchor = '''            media_source->setUserDataPath(user_data_path_cache, gDirUtilp->getUserName(), user_data_path_cef_log);'''
    once(media, anchor, '''            if (pfotenblick_remember_chatgpt)
            {
                const std::string profile = gDirUtilp->getExpandedFilename(
                    LL_PATH_USER_SETTINGS, pfotenblick::ChatGPTProfileDirectory);
                if (gSavedSettings.getBOOL(pfotenblick::ChatGPTClearProfile))
                {
                    // This is reached before opening the dedicated profile.
                    // Only an explicit "clear cookies" request sets this flag.
                    if (LLFile::isdir(profile)) gDirUtilp->deleteDirAndContents(profile);
                    if (LLFile::isdir(profile))
                    {
                        delete media_source;
                        LL_WARNS("Media") << "ChatGPT profile reset is pending; refusing to reuse its old session" << LL_ENDL;
                        return nullptr;
                    }
                    gSavedSettings.setBOOL(pfotenblick::ChatGPTClearProfile, false);
                }
                user_data_path_cache = profile;
                LL_INFOS("Media") << "Pfotenblick: persistent ChatGPT profile ready" << LL_ENDL;
            }
            media_source->setUserDataPath(user_data_path_cache, gDirUtilp->getUserName(), user_data_path_cef_log,
                                         pfotenblick_remember_chatgpt);''')
    anchor = 'void LLViewerMedia::clearAllCookies()\n{'
    once(media, anchor, anchor + '''
    // Also cover a saved ChatGPT profile when its browser has not been opened.
    gSavedSettings.setBOOL(pfotenblick::ChatGPTClearProfile, true);
''')
    anchor = '        media_source->injectOpenIDCookie();'
    once(media, anchor, '''        // ChatGPT has its own login, with no imported Second Life credentials.
        if (!isPfotenblickChatGPTMedia(this, mTarget)) media_source->injectOpenIDCookie();''')
    api = source / 'indra/llplugin/llpluginclassmedia.h'
    anchor = '    void    setUserDataPath(const std::string &user_data_path_cache, const std::string &username, const std::string &user_data_path_cef_log);'
    once(api, anchor, anchor[:-2] + ', bool pfotenblick_chatgpt_profile = false);')
    api = source / 'indra/llplugin/llpluginclassmedia.cpp'
    anchor = '                                         const std::string &user_data_path_cef_log)'
    once(api, anchor, anchor[:-1] + ', bool pfotenblick_chatgpt_profile)')
    anchor = '    message.setValue("cache_path", user_data_path_cache);'
    once(api, anchor, anchor + '\n    message.setValueBoolean("pfotenblick_chatgpt_profile", pfotenblick_chatgpt_profile);')
    plugin = source / 'indra/media_plugins/cef/media_plugin_cef.cpp'
    text = plugin.read_text(encoding='utf-8')
    begin = '                mRootCachePath = user_data_path_cache + "cef_cache";'
    end = '# endif'
    if 'mRootCachePath = pfotenblick::browserProfilePath(' not in text:
        if text.count(begin) != 1:
            raise ValueError('Pinned CEF profile path changed')
        start = text.index(begin)
        stop = text.index(end, start) + len(end)
        replacement = '''                // Only the dedicated ChatGPT owner can request this stable path.
# if LL_WINDOWS
                const auto profile_process_id = _getpid();
# else
                const auto profile_process_id = getpid();
# endif
                mRootCachePath = pfotenblick::browserProfilePath(
                    user_data_path_cache, message_in.getValueBoolean("pfotenblick_chatgpt_profile"),
                    path_separator, static_cast<std::uint64_t>(profile_process_id));'''
        plugin.write_text(text[:start] + replacement + text[stop:], encoding='utf-8')
    settings = source / 'indra/newview/app_settings/settings.xml'
    tree = ET.parse(settings)
    declare_setting(tree.getroot())
    tree.write(settings, encoding='utf-8', xml_declaration=True)
    print('ChatGPT session integrated: dedicated persistent untrusted profile, shared entry points, single owner and explicit cookie reset.')
