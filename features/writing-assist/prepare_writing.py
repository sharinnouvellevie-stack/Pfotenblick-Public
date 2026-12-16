"""Package German writing assistance for the existing viewer's native editors."""
from copy import deepcopy
import json
import xml.etree.ElementTree as ET

from dictionary_bundle import build as build_dictionary

LANGUAGE = "Pfotenblick Deutsch"
LIST_NAME = "Pfotenblick – Deutsche Tippfehler"
SETTINGS_FILE = "settings_pfotenblick.xml"
SPELLING = LANGUAGE + ",Second Life Glossary"
PROTECTED = {"wen", "wenn", "wider", "wieder", "weider", "seit", "seid", "das", "dass",
             "nix", "nickt", "ist", "isst", "morgen", "Morgen", "Maow", "miau",
             "Neko", "Alex", "Nora", "Mia", "SL", "IM", "TP", "HUD", "/me"}


def map_node(values):
    result = ET.Element("map")
    for key, value in values.items():
        ET.SubElement(result, "key").text = key
        if isinstance(value, ET.Element):
            result.append(value)
        else:
            ET.SubElement(result, "string").text = value
    return result


def correction_pairs(folder, filename="corrections.json"):
    pairs = json.loads((folder / filename).read_text(encoding="utf-8"))
    result = {}
    for source, target in pairs.items():
        if source == target or source in PROTECTED:
            continue
        if not source.isalpha() or len(source) < 4 or not target.strip():
            raise ValueError(f"Invalid automatic correction: {source!r}")
        for key, value in ((source, target), (source.capitalize(), target[0].upper() + target[1:]),
                           (source.upper(), target.upper())):
            if key in PROTECTED:
                raise ValueError(f"Protected word in correction list: {key}")
            for punctuation in ("", ".", ",", "..."):
                result[key + punctuation] = value + punctuation
    return result


def write_xml(tree, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(tree).write(path, encoding="utf-8", xml_declaration=True)


def prepare(source, overlay, folder, settings_root):
    pairs = correction_pairs(folder)
    root = ET.Element("llsd")
    array = ET.SubElement(root, "array")
    array.append(map_node({"name": LIST_NAME, "replacements": map_node(dict(sorted(pairs.items())))}))
    for relative in ("app_settings/autoreplace.xml", "app_settings/pfotenblick/autoreplace_de.xml"):
        write_xml(deepcopy(root), overlay / relative)
    previous = ET.Element("llsd")
    ET.SubElement(previous, "array").append(map_node({"name": LIST_NAME,
        "replacements": map_node(dict(sorted(correction_pairs(folder, "baseline_v1.json").items())))}))
    write_xml(previous, overlay / "app_settings/pfotenblick/autoreplace_baseline_v1.xml")

    dictionaries = source / "app_settings/dictionaries"
    target = overlay / "app_settings/dictionaries"
    target.mkdir(parents=True, exist_ok=True)
    dictionary_source = build_dictionary(folder, overlay)
    catalog = ET.parse(dictionaries / "dictionaries.xml").getroot()
    entry = map_node({"name": "pfotenblick_de", "language": LANGUAGE})
    ET.SubElement(entry, "key").text = "is_primary"
    ET.SubElement(entry, "boolean").text = "1"
    catalog.find("array").append(entry)
    write_xml(catalog, target / "dictionaries.xml")
    write_xml(ET.fromstring(ET.tostring(entry)), overlay / "app_settings/pfotenblick/dictionary_entry.xml")

    glossary = (dictionaries / "sl.dic").read_bytes().splitlines()[1:]
    sl_words = json.loads((folder / "sl_words.json").read_text(encoding="utf-8"))
    if any(not word or "\n" in word or "/" in word for word in sl_words):
        raise ValueError("Invalid supplementary glossary word")
    for word in (item.encode("utf-8") for item in sl_words):
        if word not in glossary:
            glossary.append(word)
    (target / "sl.dic").write_bytes(str(len(glossary)).encode() + b"\n" + b"\n".join(glossary) + b"\n")

    children = list(settings_root.find("map"))
    for key, desired in (("AutoReplace", "1"), ("SpellCheck", "1"), ("SpellCheckDictionary", SPELLING)):
        for index, child in enumerate(children[:-1]):
            if child.tag == "key" and child.text == key:
                values = list(children[index + 1])
                for pos, field in enumerate(values[:-1]):
                    if field.tag == "key" and field.text == "Value":
                        values[pos + 1].text = desired
                        break
                break
        else:
            raise ValueError(f"Missing viewer setting: {key}")

    panel = ET.parse(source / "skins/default/xui/en/panel_preferences_chat.xml").getroot()
    tabs = panel.find("tab_container")
    if tabs is None or tabs.find("panel[@name='PfotenblickWriting']") is not None:
        raise ValueError("Unexpected chat preferences structure")
    tabs.insert(0, ET.parse(folder / "chat_writing.xml").getroot())
    write_xml(panel, overlay / "skins/default/xui/en/panel_preferences_chat.xml")
    localized = ET.parse(source / "skins/default/xui/de/panel_preferences_chat.xml").getroot()
    ET.SubElement(localized.find("tab_container"), "panel", name="PfotenblickWriting", label="Schreibhilfe")
    write_xml(localized, overlay / "skins/default/xui/de/panel_preferences_chat.xml")

    return {"version": 2, "language": LANGUAGE, "dictionary_setting": SPELLING,
            "settings_file": SETTINGS_FILE, "list_name": LIST_NAME,
            "replacement_count": len(pairs), "offline": True,
            "dictionary_source": dictionary_source, "sl_word_forms": len(sl_words)}
