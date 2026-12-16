"""Open ordinary ChatGPT in the viewer's existing, untrusted-content browser.

Only XUI data changes. The callback and CEF runtime already exist in the
verified native build; no API key, local model, or SL chat capture is added.
"""
import argparse
import json
from pathlib import Path
import xml.etree.ElementTree as ET

URL = "https://chatgpt.com/"
CALLBACK = "Advanced.WebBrowserTest"
BUTTON = "pfotenblick_chatgpt"
MENU = "Pfotenblick ChatGPT"
BUTTON_WIDTH = 88
BUTTON_PAD = 6
BASE_WIDTH = {"en": 319, "de": 349}
BROWSER_FILES = (
    "slplugin.exe", "llplugin/media_plugin_cef.dll", "llplugin/libcef.dll",
    "llplugin/libEGL.dll", "llplugin/libGLESv2.dll", "llplugin/dullahan_host.exe",
)
NATIVE_MARKER = b"Pfotenblick: native ChatGPT navigation ready"
FILES = tuple(f"skins/default/xui/{lang}/{name}.xml"
              for lang in ("en", "de")
              for name in ("panel_navigation_bar", "menu_viewer"))


def navigation_width(panel, language, *, chat_present=True):
    width = BASE_WIDTH[language] + (BUTTON_WIDTH + BUTTON_PAD if chat_present else 0)
    wardrobe = panel.find("button[@name='pfotenblick_wardrobe_button']")
    if wardrobe is not None:
        expected = 94 if language == 'en' else 128
        if wardrobe.get('width') != str(expected) or wardrobe.get('left_pad') != '6':
            raise ValueError('Wardrobe navigation geometry is incorrect')
        width += expected + 6
    for name, original_width in (('About_Land', 43), ('PersonalLighting', 60 if language == 'en' else 90)):
        button = panel.find(f"button[@name='{name}']")
        if button is not None and button.get('visible') == 'false':
            if button.get('width') != '0':
                raise ValueError(f'Hidden navigation button still reserves space: {name}')
            width -= original_width + 7
    return width


def check_runtime(payload):
    binary = payload / "FirestormOS-Pfotenblick.exe"
    data = binary.read_bytes()
    if CALLBACK.encode("ascii") not in data:
        raise ValueError("The verified viewer lacks the internal-browser callback")
    if NATIVE_MARKER not in data:
        raise ValueError("The viewer lacks the native ChatGPT navigation fix; a new native build is required")
    for name in BROWSER_FILES:
        if not (payload / name).is_file():
            raise ValueError(f"Missing internal-browser dependency: {name}")


def check(payload, *, require_runtime=True):
    if require_runtime:
        check_runtime(payload)
    for lang in ("en", "de"):
        xui = payload / f"skins/default/xui/{lang}"
        nav = ET.parse(xui / "panel_navigation_bar.xml").getroot().find(
            ".//layout_panel[@name='navigation_buttons_visibility_panel']")
        if nav is None:
            raise ValueError(f"Navigation panel missing: {lang}")
        buttons = nav.findall(f"button[@name='{BUTTON}']")
        if len(buttons) != 1:
            raise ValueError(f"Expected exactly one ChatGPT button: {lang}")
        button = buttons[0]
        if int(nav.get("right")) != navigation_width(nav, lang):
            raise ValueError(f"ChatGPT navigation width is incorrect: {lang}")
        if button.get("width") != str(BUTTON_WIDTH) or button.get("left_pad") != str(BUTTON_PAD):
            raise ValueError(f"ChatGPT button geometry is incorrect: {lang}")
        children = list(nav)
        homes = nav.find("button[@name='pfotenblick_homes']")
        if homes is None or children.index(button) != children.index(homes) + 1:
            raise ValueError(f"ChatGPT must follow the three-home button: {lang}")
        menu = ET.parse(xui / "menu_viewer.xml").getroot().find("menu[@name='Communicate']")
        entries = [] if menu is None else menu.findall(f"menu_item_call[@name='{MENU}']")
        if len(entries) != 1:
            raise ValueError(f"Expected exactly one ChatGPT menu entry: {lang}")
        if button.get("label") != "ChatGPT" or button.find("button.commit_callback") is not None:
            raise ValueError(f"Navigation must use the native binding, not the early menu callback: {lang}")
        for control, tag in ((entries[0], "menu_item_call.on_click"),):
            action = control.find(tag)
            if (control.get("label") != "ChatGPT" or action is None or
                    action.get("function") != CALLBACK or action.get("parameter") != URL):
                raise ValueError(f"ChatGPT must open the normal HTTPS site internally: {lang}")
    return {"version": 2, "url": URL, "callback": CALLBACK,
            "navigation_binding": "native", "browser_target": BUTTON,
            "internal_browser": True, "ordinary_chat": True,
            "api_integration": False, "automatic_sl_chat_transfer": False,
            "entry_points": ["navigation button", "Communicate menu"],
            "browser_files": list(BROWSER_FILES)}


def stage(source, overlay, *, require_runtime=True):
    if require_runtime:
        check_runtime(source)
    for lang in ("en", "de"):
        xui = f"skins/default/xui/{lang}"
        for name in ("panel_navigation_bar", "menu_viewer"):
            target = overlay / xui / f"{name}.xml"
            original = target if target.is_file() else source / xui / f"{name}.xml"
            tree = ET.parse(original)
            if name == "panel_navigation_bar":
                panel = tree.getroot().find(".//layout_panel[@name='navigation_buttons_visibility_panel']")
                if panel is None:
                    raise ValueError(f"Navigation anchor missing: {lang}")
                existing = panel.findall(f"button[@name='{BUTTON}']")
                expected_width = navigation_width(panel, lang, chat_present=bool(existing))
                if len(existing) > 1 or int(panel.get("right")) != expected_width:
                    raise ValueError(f"Unexpected navigation layout: {lang}")
                for item in existing:
                    panel.remove(item)
                home = panel.find("button[@name='pfotenblick_homes']")
                if home is None:
                    raise ValueError(f"Three-home navigation anchor missing: {lang}")
                tooltip = ("Open ChatGPT in the viewer and sign in with your account."
                           if lang == "en" else
                           "ChatGPT im Viewer öffnen und mit deinem Konto anmelden.")
                button = ET.Element("button", name=BUTTON, label="ChatGPT", tool_tip=tooltip,
                                    follows="left|top", height="23", layout="topleft",
                                    left_pad=str(BUTTON_PAD), top_delta="0", width=str(BUTTON_WIDTH))
                panel.insert(list(panel).index(home) + 1, button)
                panel.set("right", str(navigation_width(panel, lang)))
            else:
                panel = tree.getroot().find("menu[@name='Communicate']")
                if panel is None:
                    raise ValueError(f"Communicate menu missing: {lang}")
                for item in panel.findall(f"menu_item_call[@name='{MENU}']"):
                    panel.remove(item)
                anchor = panel.find("menu_item_check[@name='Conversations']")
                if anchor is None:
                    raise ValueError(f"Conversations menu anchor missing: {lang}")
                item = ET.Element("menu_item_call", name=MENU, label="ChatGPT")
                ET.SubElement(item, "menu_item_call.on_click", function=CALLBACK, parameter=URL)
                panel.insert(list(panel).index(anchor) + 1, item)
            target.parent.mkdir(parents=True, exist_ok=True)
            tree.write(target, encoding="utf-8", xml_declaration=True)
    return check(overlay, require_runtime=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("payload", type=Path)
    print(json.dumps(check(parser.parse_args().payload)))
