"""Bind the inventory action tab before the native tab container selects it."""
from pathlib import Path
from prepare_entry import stage

BEGIN = '    // Pfotenblick inventory wardrobe action tab'
ANCHOR = '    mFilterTabs->setCommitCallback(boost::bind(&LLPanelMainInventory::onFilterSelected, this));'
BINDING = '''    // Pfotenblick inventory wardrobe action tab
    mFilterTabs->setValidateCallback([](LLUICtrl*, const LLSD& selected) {
        if (selected.asString() != "pfotenblick_wardrobe_tab")
            return true;
        // Finish the tab event before opening the wardrobe, preserving focus.
        doOnIdleOneTime([]() {
            LLFloaterReg::showInstance("pfotenblick_inventory");
        });
        // This action must never enter the inventory-filter callback with a
        // plain panel in place of the active LLInventoryPanel.
        return false;
    });
    // End Pfotenblick inventory wardrobe action tab'''
MARKER_LINE = '    LL_INFOS("Inventory") << "Pfotenblick: native inventory wardrobe tab ready" << LL_ENDL;'
CAST_ANCHOR = '        mActivePanel = (LLInventoryPanel*)mFilterTabs->getCurrentPanel();'
SAFE_ACTIVE = '''        mActivePanel = dynamic_cast<LLInventoryPanel*>(mFilterTabs->getCurrentPanel());
        if (!mActivePanel)
            mActivePanel = mAllItemsPanel;'''


def apply(source):
    target = source / 'indra/newview'
    path = target / 'llpanelmaininventory.cpp'
    text = path.read_text(encoding='utf-8')
    include = '#include "llcallbacklist.h"'
    if include not in text:
        anchor = '#include "llfloaterreg.h"'
        if text.count(anchor) != 1:
            raise ValueError('Native inventory callback include anchor missing')
        text = text.replace(anchor, anchor + '\n' + include)
    if BINDING not in text:
        if BEGIN in text or text.count(ANCHOR) != 1:
            raise ValueError('Native inventory tab integration anchor missing')
        text = text.replace(ANCHOR, ANCHOR + '\n\n' + BINDING + '\n' + MARKER_LINE)
    if SAFE_ACTIVE not in text:
        if text.count(CAST_ANCHOR) != 1:
            raise ValueError('Native inventory selection cast anchor missing')
        text = text.replace(CAST_ANCHOR, SAFE_ACTIVE)
    path.write_text(text, encoding='utf-8')
    stage(target, target, require_runtime=False, include_navigation=False)
    print('Native inventory wardrobe action tab integrated with selection validation and deferred opening.')
