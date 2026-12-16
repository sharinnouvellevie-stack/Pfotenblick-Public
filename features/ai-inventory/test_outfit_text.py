"""Check the real wardrobe XML and the native copy-button path."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

from apply_ai import check, stage_ui

HERE = Path(__file__).resolve().parent


class OutfitTextTests(unittest.TestCase):
    def test_bilingual_preview_is_idempotent_and_photo_export_stays_separate(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for lang in ('de', 'en'):
                relative = f'skins/default/xui/{lang}/floater_pfotenblick_inventory.xml'
                dest = root / relative
                dest.parent.mkdir(parents=True)
                shutil.copyfile(HERE.parent / 'inventory' / dest.name.replace('inventory.xml', f'inventory_{lang}.xml'), dest)
            stage_ui(root, root)
            initial = {p: p.read_bytes() for p in root.rglob('*.xml')}
            stage_ui(root, root)
            self.assertEqual(initial, {p: p.read_bytes() for p in root.rglob('*.xml')})
            check(root, require_runtime=False)
            for file in initial:
                ui = ET.parse(file)
                tab = ui.find(".//panel[@name='ai_outfit_text_tab']")
                self.assertIsNotNone(tab.find("scroll_list[@name='ai_text_outfits']"))
                self.assertEqual(tab.find("button[@name='ai_copy_text']").get('enabled'), 'false')
                self.assertIsNone(tab.find(".//*[@name='ai_photos']"))
                self.assertIsNotNone(ui.find(".//panel[@name='ai_share_tab']/button[@name='ai_sync']"))

    def test_copy_click_validates_the_preview_before_touching_clipboard(self):
        compiler = shutil.which('g++')
        if not compiler:
            self.skipTest('behavior harness requires g++; full native build also compiles these methods')
        native = (HERE / 'pfotenblickai.cpp').read_text(encoding='utf-8')
        quote = native[native.index('std::string quoteOutfitName'):native.index('bool loadedInventory')]
        click = native[native.index('void PfotenblickAiShare::copyOutfitText'):native.index('void PfotenblickAiShare::begin')]
        fixture = r'''
#include <cassert>
#include <map>
#include <string>
struct Outfit { std::string name; const std::string& getName() const { return name; } };
std::map<int, Outfit> inventory;
const Outfit* shareableOutfit(int id) {
    auto iter = inventory.find(id); return iter == inventory.end() ? nullptr : &iter->second;
}
struct Owner { std::string getString(const std::string& str) const { return str; } };
std::string clipboard;
int opened = 0;
bool clipboardWorks = true;
struct Window {
    bool copyTextToClipboard(const std::string& s) {
        if (!clipboardWorks) return false;
        clipboard = s; return true;
    }
    Window* getWindow() { return this; }
} window;
Window* gViewerWindow = &window;
const std::string& utf8str_to_wstring(const std::string& s) { return s; }
struct LLWeb {
    static void loadURLInternal(const std::string& url, const std::string& target) {
        assert(url == "https://chatgpt.com/");
        assert(target == "pfotenblick_chatgpt");
        ++opened;
    }
};
struct PfotenblickAiShare {
    struct Handle { Owner owner; Owner* get() { return &owner; } } mOwner;
    std::map<int, std::string> mOutfitText;
    bool ready = true;
    std::string status;
    bool outfitTextReady() const { return ready; }
    void textMessage(const std::string& msg) { status = msg; }
    void copyOutfitText();
};
'''
        cases = r'''
int main() {
    PfotenblickAiShare share;
    inventory = {{1, {"Jäckchen"}}, {2, {"Zeile\n\"B\""}}, {3, {"Nicht markiert"}}};
    share.copyOutfitText();
    assert(opened == 0 && clipboard.empty());
    share.mOutfitText = {{1, "Jäckchen"}, {2, "Zeile\n\"B\""}};
    share.ready = false;
    share.copyOutfitText();
    assert(opened == 0 && clipboard.empty());
    share.ready = true;
    clipboardWorks = false;
    share.copyOutfitText();
    assert(opened == 0 && clipboard.empty() && share.status == "ai_text_clipboard_error");
    clipboardWorks = true;
    share.copyOutfitText();
    assert(opened == 1 && share.status == "ai_text_copied");
    assert(clipboard == "ai_text_prefix\n- \"Jäckchen\"\n- \"Zeile\\u000a\\\"B\\\"\"\n\nai_text_question ");
    const auto previous = clipboard;
    inventory[1].name = "Umbenannt";
    share.copyOutfitText();
    assert(opened == 1 && clipboard == previous && share.status == "ai_text_changed");
    inventory.erase(1);
    share.copyOutfitText();
    assert(opened == 1 && clipboard == previous && share.status == "ai_text_changed");
}
'''
        with tempfile.TemporaryDirectory() as temp:
            src = Path(temp) / 'test.cpp'
            exe = Path(temp) / ('test.exe' if os.name == 'nt' else 'test')
            src.write_text(fixture + quote + click + cases, encoding='utf-8')
            subprocess.run([compiler, '-std=c++17', '-Wall', '-Wextra', '-Werror', str(src), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], check=True)
