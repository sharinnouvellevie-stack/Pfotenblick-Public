"""Install the in-process cat and current Neko artwork into pinned Firestorm source."""
import argparse
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET


def replace_once(path, before, after):
    text = path.read_text(encoding="utf-8")
    if after in text:
        return
    if text.count(before) != 1:
        raise ValueError(f"Expected exactly one integration anchor in {path}: {before[:70]!r}")
    path.write_text(text.replace(before, after), encoding="utf-8")


def apply(source):
    here = Path(__file__).resolve().parent
    repo = here.parents[1]
    window = source / "indra/llwindow"
    target = window / "pfotenblick_cat"
    target.mkdir(parents=True, exist_ok=True)
    for name in ("animation.h", "integrated_cat.h", "integrated_cat.cpp"):
        shutil.copyfile(here / name, target / name)
    replace_once(window / "llwindowwin32.cpp", '#include "llwindowwin32.h"',
                 '#include "llwindowwin32.h"\n#include "pfotenblick_cat/integrated_cat.h"')
    replace_once(window / "llwindowwin32.cpp", 'self->mhDCThrd = GetDC(handle);',
                 'self->mhDCThrd = GetDC(handle);\n'
                 '                if (pfotenblick::attachTitlebarCat(handle))\n'
                 '                    LL_INFOS("Window") << "Pfotenblick: integrated title-bar cat attached" << LL_ENDL;\n'
                 '                else\n'
                 '                    LL_WARNS("Window") << "Pfotenblick: integrated title-bar cat could not start" << LL_ENDL;')
    anchor = ('LRESULT CALLBACK LLWindowWin32::mainWindowProc(HWND h_wnd, UINT u_msg, WPARAM w_param, LPARAM l_param)\n'
              '{\n    ASSERT_WINDOW_THREAD();\n    LL_PROFILE_ZONE_SCOPED_CATEGORY_WIN32;')
    replace_once(window / "llwindowwin32.cpp", anchor, anchor +
                 '\n\n    if (pfotenblick::handleTitlebarCatMessage(h_wnd, u_msg, w_param, l_param))\n        return 0;')
    cmake = window / "CMakeLists.txt"
    text = cmake.read_text(encoding="utf-8")
    marker = "# Pfotenblick built-in title-bar cat"
    if marker not in text:
        text += ('\n' + marker + '\nif (WINDOWS)\n'
                 '  target_sources(llwindow PRIVATE pfotenblick_cat/integrated_cat.cpp)\n'
                 '  set_source_files_properties(pfotenblick_cat/integrated_cat.cpp PROPERTIES SKIP_PRECOMPILE_HEADERS TRUE)\n'
                 '  target_link_libraries(llwindow gdiplus dwmapi ole32)\nendif ()\n')
        cmake.write_text(text, encoding="utf-8")
    resource = source / "indra/newview/res/viewerRes.rc"
    text = resource.read_text(encoding="utf-8")
    resource_line = '60123 RCDATA "${CMAKE_CURRENT_SOURCE_DIR}/res/pfotenblick_cat.png"'
    if resource_line not in text:
        if "60123" in text:
            raise ValueError("Cat resource ID already used")
        resource.write_text(text + '\n// Pfotenblick built-in title-bar cat\n' + resource_line + '\n', encoding="utf-8")
    shutil.copyfile(here / "assets/cat.png", resource.with_name("pfotenblick_cat.png"))

    # Keep the installed Neko artwork in full builds at the same revision as the
    # small design update; do not replace it with the older badge graphics.
    import importlib.util
    spec = importlib.util.spec_from_file_location("pfotenblick_theme", repo / "design/neko/create_theme.py")
    theme = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(theme)
    output = repo / "build/neko-integrated"
    output.mkdir(parents=True, exist_ok=True)
    theme.build(output)
    skins = source / "indra/newview/skins"
    shutil.copytree(output / "pfotenblick_neko", skins / "firestorm/themes/pfotenblick_neko", dirs_exist_ok=True)
    catalog = ET.parse(skins / "skins.xml")
    array = None
    for mapping in catalog.getroot().iter("map"):
        children = list(mapping)
        values = {children[i].text: children[i+1] for i in range(0, len(children)-1, 2)}
        if values.get("folder") is not None and values["folder"].text == "firestorm":
            array = values.get("themes")
            break
    if array is None or array.tag != "array":
        raise ValueError("Firestorm theme catalog not found")
    if not any(node.text == "pfotenblick_neko" for node in array.iter("string")):
        entry = ET.SubElement(array, "map")
        for key, value in (("name", "Pfotenblick Neko"), ("folder", "pfotenblick_neko")):
            ET.SubElement(entry, "key").text = key
            ET.SubElement(entry, "string").text = value
    catalog.write(skins / "skins.xml", encoding="utf-8", xml_declaration=True)

    manifest = source / "indra/newview/viewer_manifest.py"
    replace_once(manifest, 'self.run_command([possible_path,', 'self.run_command([nsis_path,')
    import sys
    homes = repo / "features/homes"
    if str(homes) not in sys.path:
        sys.path.insert(0, str(homes))
    from apply_homes import apply as apply_homes
    apply_homes(source)
    chat = repo / "features/chatgpt-chat"
    if str(chat) not in sys.path:
        sys.path.insert(0, str(chat))
    from apply_chat import apply as apply_chat
    apply_chat(source)
    inventory = repo / "features/inventory"
    if str(inventory) not in sys.path:
        sys.path.insert(0, str(inventory))
    from apply_inventory import apply as apply_inventory
    apply_inventory(source)
    ai = repo / "features/ai-inventory"
    if str(ai) not in sys.path:
        sys.path.insert(0, str(ai))
    from apply_ai import apply as apply_ai
    apply_ai(source)
    entry = repo / "features/inventory-entry"
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))
    from apply_entry import apply as apply_entry
    apply_entry(source)
    smooth = repo / "features/smooth-mode"
    if str(smooth) not in sys.path:
        sys.path.insert(0, str(smooth))
    from apply_smooth import apply as apply_smooth
    apply_smooth(source)
    from apply_session import apply as apply_chat_session
    apply_chat_session(source)
    print("Integrated cat: native window creation, message handling, embedded sprite resource and current Neko artwork applied")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    apply(parser.parse_args().source.resolve())
