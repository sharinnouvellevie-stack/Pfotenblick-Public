"""Integrate the reference layout into the pinned viewer before compilation."""
from pathlib import Path
import sys
base=Path(sys.argv[1])/'indra'/'newview'

def change(filename,old,new,count=1):
    p=base/filename
    s=p.read_text(encoding="utf-8")
    if s.count(old)!=count:
        raise RuntimeError(f'{p}: {old[:55]} expected {count}, found {s.count(old)}')
    p.write_text(s.replace(old,new),encoding="utf-8")

gallery='lloutfitgallery.cpp'
change('lloutfitgallery.h','    bool mGalleryCreated;', '''    bool mGalleryCreated;
    bool pbFavoritesOnly = false;
    bool pbRefilter = false;
public:
    bool pbSmartPad() const { return getName() == "outfits_gallery"; }
    void pbFilterFavorites(bool only) {
        pbFavoritesOnly = only;
        pbRefilter = true;
    }
    bool pbAvailable(const LLUUID& id) {
        auto it = mOutfitMap.find(id);
        return it != mOutfitMap.end() && it->second && pbVisible(it->second);
    }
    bool pbVisible(LLOutfitGalleryItem* item);
private:''')
change(gallery,'void LLOutfitGallery::draw()\n{','''bool LLOutfitGallery::pbVisible(LLOutfitGalleryItem* item)
{
    return !item->isHidden() && (!pbFavoritesOnly || item->isFavorite());
}

void LLOutfitGallery::draw()
{
    if (pbRefilter && mGalleryCreated) {
        pbRefilter = false;
        reArrangeRows();
    }''')
change(gallery,'(*it)->setHidden(hidden);','(*it)->setHidden(hidden || (pbFavoritesOnly && !(*it)->isFavorite()));')
change(gallery,'item->setOutfitFavorite(cat->getIsFavorite());','''if (pbFavoritesOnly && item->isFavorite() != cat->getIsFavorite()) pbRefilter = true;
            item->setOutfitFavorite(cat->getIsFavorite());''')
change(gallery,'mOutfitMap.insert(LLOutfitGallery::outfit_map_value_t(cat_id, item));','''mOutfitMap.insert(LLOutfitGallery::outfit_map_value_t(cat_id, item));
    if (pbFavoritesOnly) pbRefilter = true;''')
change(gallery,'    if(mFavorite && draw_star())','''    if (mGallery && mGallery->pbSmartPad())
    {
        static LLPointer<LLUIImage> heart = LLRender2D::getInstance()->getUIImage("PBHeart");
        static LLPointer<LLUIImage> liked = LLRender2D::getInstance()->getUIImage("PBHeartOn");
        static LLPointer<LLUIImage> check = LLRender2D::getInstance()->getUIImage("PBChosen");
        auto mark = mFavorite ? liked : heart;
        if (mark) mark->draw(border.mRight-29,border.mTop-29,26,26);
        if (mSelected && check) check->draw(border.mRight-29,border.mBottom+3,26,26);
    }
    else if(mFavorite && draw_star())''')
change(gallery,'''bool LLOutfitGalleryItem::handleMouseDown(S32 x, S32 y, MASK mask)
{''','''bool LLOutfitGalleryItem::handleMouseDown(S32 x, S32 y, MASK mask)
{
    if (mGallery && mGallery->pbSmartPad() && mUUID.notNull() &&
        x >= mPreviewIcon->getRect().mRight-32 && y >= mPreviewIcon->getRect().mTop-32) {
        toggle_favorite(mUUID);
        return true;
    }''')
change(gallery,'    return openOutfitsContent() || LLPanel::handleDoubleClick(x, y, mask);','''    if (mGallery && mGallery->pbSmartPad() && x >= mPreviewIcon->getRect().mRight-32 &&
        y >= mPreviewIcon->getRect().mTop-32) return true;
    return openOutfitsContent() || LLPanel::handleDoubleClick(x, y, mask);''')

inv='pfotenblickinventory.cpp'
change('pfotenblickinventory.h','    void wearOutfit();','''    void wearOutfit();
    void pbChange(bool append);
    LLUUID pbPrevious;
    bool pbLocked = false;
    bool pbExtras = false;
    int pbPage = 0;''')
change(inv,'#include "lltextbox.h"','#include "lltextbox.h"\n#include "lltabcontainer.h"')
change(inv,'    bind("wear_outfit", &PfotenblickInventory::wearOutfit);','''    bind("wear_outfit", &PfotenblickInventory::wearOutfit);
    getChild<LLButton>("pb_tools")->setCommitCallback([this](LLUICtrl*,const LLSD&) {
        pbExtras = !pbExtras;
        const char* tools[] = {"pb_duplicates","pb_uploads","pb_photos","pb_selection","save_outfit","ai_mark_photo","ai_mark_text"};
        for (const char* keyName : tools) getChild<LLButton>(keyName)->setVisible(pbExtras);
        getChild<LLButton>("pb_tools")->setToggleState(pbExtras);
        getChild<LLTextBox>("inventory_status")->setVisible(pbExtras);
    });
    const char* pages[] = {"pb_looks","pb_clothes","pb_favorites","pb_duplicates","pb_uploads","pb_photos","pb_selection"};
    for (int i=0; i<7; ++i) {
        getChild<LLButton>(pages[i])->setCommitCallback([this,i](LLUICtrl*,const LLSD&) {
            pbPage = i;
            getChild<LLTabContainer>("inventory_tabs")->selectTab(i==2 ? 0 : (i>2 ? i-1 : i));
            mGallery->pbFilterFavorites(i==2);
            filter();
        });
    }
    getChild<LLButton>("pb_add")->setCommitCallback([this](LLUICtrl*,const LLSD&) { pbChange(true); });
    getChild<LLButton>("pb_lock")->setCommitCallback([this](LLUICtrl*,const LLSD&) {
        pbLocked = !pbLocked;
    });
    getChild<LLButton>("pb_undo")->setCommitCallback([this](LLUICtrl*,const LLSD&) {
        if (!ready() || pbLocked || pbPrevious.isNull() || LLAppearanceMgr::instance().isOutfitLocked()) return;
        auto* cat = gInventory.getCategory(pbPrevious);
        if (cat && cat->getPreferredType()==LLFolderType::FT_OUTFIT &&
            !gInventory.isObjectDescendentOf(pbPrevious,gInventory.findCategoryUUIDForType(LLFolderType::FT_TRASH))) {
            const LLUUID prior = pbPrevious;
            pbPrevious.setNull();
            LLAppearanceMgr::instance().replaceCurrentOutfit(prior);
        }
    });
    LL_INFOS("Pfotenblick") << "Pfotenblick 30 SmartPad native gallery" << LL_ENDL;''')
change(inv,'    if (account != mAccount || grid != mGrid) {','''    if (account != mAccount || grid != mGrid) {
        pbPrevious.setNull();
        pbLocked = false;''')
change(inv,'''    getChild<LLButton>("wear_outfit")->setEnabled(active && outfit.notNull()
        && gInventory.getCategory(outfit) && !LLAppearanceMgr::instance().isOutfitLocked());''','''    const bool edit = active && !pbLocked && !LLAppearanceMgr::instance().isOutfitLocked();
    const bool selected = edit && outfit.notNull() && gInventory.getCategory(outfit) && mGallery->pbAvailable(outfit);
    getChild<LLButton>("wear_outfit")->setEnabled(selected);
    getChild<LLButton>("pb_add")->setEnabled(selected);
    getChild<LLButton>("pb_undo")->setEnabled(edit && pbPrevious.notNull() && gInventory.getCategory(pbPrevious));
    getChild<LLButton>("pb_lock")->setToggleState(pbLocked);
    getChild<LLButton>("pb_looks")->setToggleState(pbPage==0);
    getChild<LLButton>("pb_clothes")->setToggleState(pbPage==1);
    getChild<LLButton>("pb_favorites")->setToggleState(pbPage==2);''')
s=(base/inv).read_text(encoding='utf-8')
change(inv,s[s.index('void PfotenblickInventory::wearOutfit()'):s.index('void PfotenblickInventory::saveOutfit()')],'''void PfotenblickInventory::wearOutfit() { pbChange(false); }

void PfotenblickInventory::pbChange(bool append) {
    auto& mgr = LLAppearanceMgr::instance();
    if (!ready() || pbLocked || mgr.isOutfitLocked()) return;
    const LLUUID id = mGallery->getSelectedOutfitUUID();
    if (id.isNull() || !validFolder(id) || !gInventory.getCategory(id) || !mGallery->pbAvailable(id)) return;
    if (append && !mgr.getCanAddToCOF(id)) return;
    if (!append && !mgr.getCanReplaceCOF(id)) return;
    // A saved outfit can be restored exactly only when no unsaved changes were present.
    pbPrevious = mgr.isOutfitDirty() ? LLUUID::null : mgr.getBaseOutfitUUID();
    if (append) mgr.addCategoryToCurrentOutfit(id);
    else mGallery->wearSelectedOutfit();
}

''')

change('lltoolbarview.cpp','#include "lltoolbarview.h"','''#include "lltoolbarview.h"
#include "fsnearbychatcontrol.h"
#include "llvoiceclient.h"''')
change('lltoolbarview.cpp','bool LLToolBarView::postBuild()\n{','''bool LLToolBarView::postBuild()
{
    getChild<LLButton>("pb_send")->setCommitCallback([this](LLUICtrl*,const LLSD&) {
        auto* entry = getChild<FSNearbyChatControl>("default_chat_bar");
        if (entry->isInVisibleChain() && entry->getEnabled()) {
            entry->setFocus(true);
            entry->handleKeyHere(KEY_RETURN,MASK_NONE);
        }
    });
    getChild<LLButton>("pb_voice")->setCommitCallback([](LLUICtrl*,const LLSD&) {
        auto* voice = LLVoiceClient::getInstance();
        if (voice && voice->voiceEnabled()) voice->toggleUserPTTState();
    });''')
change('lltoolbarview.cpp','void LLToolBarView::draw()\n{','''void LLToolBarView::draw()
{
    auto* pbVoiceClient = LLVoiceClient::getInstance();
    getChild<LLButton>("pb_voice")->setToggleState(pbVoiceClient && pbVoiceClient->getUserPTTState());''')

# Leave menu item bindings, keyboard shortcuts and submenu positioning native.
change('llviewermenu.cpp','gMenuBarView->setRect(LLRect(0, menu_bar_holder->getRect().mTop, 0, menu_bar_holder->getRect().mTop - MENU_BAR_HEIGHT));',
'''gMenuBarView->setRect(LLRect(50, menu_bar_holder->getRect().mTop-9, 50, menu_bar_holder->getRect().mTop-9 - MENU_BAR_HEIGHT));''')
change('../llui/llmenugl.cpp','''void LLMenuBarGL::arrange( void )
{
    U32 pos = 0;''','''void LLMenuBarGL::arrange( void )
{
    const U32 pbSpace = getName()=="Main Menu" ? 6U : 0U;
    U32 pos = 0;''')
change('../llui/llmenugl.cpp','            pos += item->getNominalWidth();','            pos += item->getNominalWidth() + pbSpace;')
# Track additions independently of IM counts. Opening the well acknowledges pending notices.
change('llchiclet.h','    LOG_CLASS(LLNotificationChiclet);','''    LOG_CLASS(LLNotificationChiclet);
public:
    inline static bool pbPending = false;
private:''')
change('llchiclet.cpp','void LLNotificationChiclet::setCounter(S32 counter)\n{','''void LLNotificationChiclet::setCounter(S32 counter)
{
    if (counter > getCounter()) pbPending = true;
    if (counter <= 0) pbPending = false;''')
change('llstatusbar.cpp','mFPSText->setText(llformat("%.1f", fps));','mFPSText->setText(llformat("%.1f FPS", fps));')
change('llstatusbar.cpp','#include "llstatusbar.h"','#include "llstatusbar.h"\n#include "llweb.h"\n#include "llchiclet.h"')
change('llstatusbar.cpp','bool LLStatusBar::postBuild()\n{','''bool LLStatusBar::postBuild()
{
    getChild<LLButton>("pb_ai")->setCommitCallback([](LLUICtrl*,const LLSD&) {
        LLWeb::loadURLInternal("https://chatgpt.com/", "pfotenblick_chatgpt");
    });
    getChild<LLButton>("pb_homes")->setCommitCallback([](LLUICtrl*,const LLSD&) {
        LLFloaterReg::toggleInstance("pfotenblick_homes");
    });
    getChild<LLButton>("pb_home")->setCommitCallback([](LLUICtrl*,const LLSD&) {
        auto* r = gAgent.getRegion();
        if (r && (gAgent.isGodlike() || !r->isPrelude()) &&
            !gRlvHandler.hasBehaviour(RLV_BHVR_TPLM) && !gRlvHandler.hasBehaviour(RLV_BHVR_TPLOC))
            gAgent.teleportHome();
    });
    getChild<LLButton>("pb_star")->setCommitCallback([this](LLUICtrl*,const LLSD&) {
        onContextMenuItemClicked("landmark");
    });
    getChild<LLButton>("pb_bell")->setCommitCallback([](LLUICtrl*,const LLSD&) {
        LLFloaterReg::toggleInstance("notification_well_window");
    });
    getChild<LLButton>("pb_region")->setCommitCallback([this](LLUICtrl*,const LLSD&) {
        if (!gRlvHandler.hasBehaviour(RLV_BHVR_SHOWLOC)) onInfoButtonClicked();
    });
    getChild<LLButton>("pb_money")->setCommitCallback([](LLUICtrl*,const LLSD&) {
        LLFloaterReg::showInstance("buy_currency");
    });''')
change('llstatusbar.cpp','''    updateHealth();
    LLPanel::draw();''','''    updateHealth();
    // The compact status row uses the viewer's own masked balance and location policy.

    mBalancePanel->setVisible(false);
    mParcelInfoPanel->setVisible(false);
    mOmnifilterPanel->setVisible(false);
    mSearchPanel->setVisible(false);
    mBandwidthButton->setVisible(false);
    mSGBandwidth->setVisible(false);
    mSGPacketLoss->setVisible(false);
    const S32 left = gMenuBarView->getRect().mRight + 6;
    S32 edge = getRect().getWidth() - 3;
    auto reserve = [&edge,left](LLView* view, S32 width, bool wanted) {
        const bool show = wanted && edge - width >= left;
        view->setVisible(show);
        if (!show) return;
        edge -= width;
        if (view->getRect().getWidth()!=width) view->reshape(width,32);
        if (view->getRect().mLeft!=edge) view->setOrigin(edge,3);
        edge -= 3;
    };
    auto* bell = getChild<LLButton>("pb_bell");
    reserve(bell,36,true);
    if (LLFloaterReg::instanceVisible("notification_well_window"))
        LLNotificationChiclet::pbPending = false;
    const bool pending = LLNotificationChiclet::pbPending;
    const LLColor4 tint = pending ? LLColor4(1.f,.14f,.18f,1.f) : LLColor4(.2f,1.f,.5f,1.f);
    bell->setImageOverlay("PBBell", LLFontGL::HCENTER, tint);
    bell->setImageOverlaySelectedColor(tint);
    const S32 mediaWidth = mTimeMediaPanel->getRect().getWidth();
    const bool media = mTextTime->getVisible() && edge-mediaWidth >= left;
    mTimeMediaPanel->setVisible(media);
    if (media) {
        edge -= mediaWidth;
        mTimeMediaPanel->setOrigin(edge,10);
        edge -= 3;
    }
    auto* wallet = getChild<LLButton>("pb_money");
    reserve(wallet,96,gSavedSettings.getBOOL("FSShowCurrencyBalanceInStatusbar"));
    if (wallet->getVisible()) wallet->setLabel(mBoxBalance->getText());
    const bool compact = edge-left < 440;
    auto* homes = getChild<LLButton>("pb_homes");
    auto* ai = getChild<LLButton>("pb_ai");
    reserve(homes,compact?65:100,true);
    homes->setLabel(std::string(compact?"3 Heim":"3 Zuhause"));
    reserve(getChild<LLButton>("pb_home"),36,true);
    reserve(ai,compact?52:90,true);
    ai->setLabel(std::string(compact?"GPT":"ChatGPT"));
    const bool location = gAgent.getRegion() && !gRlvHandler.hasBehaviour(RLV_BHVR_SHOWLOC)
        && edge-left >= 154;
    reserve(getChild<LLButton>("pb_star"),34,location);
    auto* place = getChild<LLButton>("pb_region");
    reserve(place,edge-left,location);
    if (location) {
        std::string label;
        buildLocationString(label,true);
        place->setLabel(label);
    } else place->setLabel(std::string());
    LLPanel::draw();''')

# Group pictures remain opt-in. Accept exactly on the existing attachment click.
change('lltoastgroupnotifypanel.cpp','        mInventoryOffer = new LLOfferInfo(payload["inventory_offer"]);','''        mInventoryOffer = new LLOfferInfo(payload["inventory_offer"]);
        if (mInventoryOffer->mType == LLAssetType::AT_TEXTURE) {
            pAttachLink->setText(std::string("Bild ansehen  -  ") + payload["inventory_name"].asString());
            pAttachLink->setToolTip(LLStringExplicit("Bild ins Inventar aufnehmen und mit Behalten / Verwerfen anzeigen"));
        }''')
change('llviewermessage.cpp','''class LLOpenTaskGroupOffer : public LLInventoryAddedObserver
{
protected:''','''class LLOpenTaskGroupOffer : public LLInventoryAddedObserver
{
public:
    LLOpenTaskGroupOffer(LLAssetType::EType type, const std::string& name, const LLUUID& folder)
        : pbTexture(type == LLAssetType::AT_TEXTURE), pbName(name), pbFolder(folder) {}
private:
    bool pbTexture;
    std::string pbName;
    LLUUID pbFolder;
protected:''')
change('llviewermessage.cpp','opener = new LLOpenTaskGroupOffer;', 'opener = new LLOpenTaskGroupOffer(mType, mDesc, mFolderID);',2)
change('llviewermessage.cpp','''        //open_inventory_offer(added, "group_offer");
        if (gSavedSettings.getBOOL("ShowNewInventory"))''','''        if (pbTexture) {
            uuid_vec_t matches;
            for (const auto& id : added) {
                auto* item = gInventory.getItem(id);
                if (item && item->getActualType()==LLAssetType::AT_TEXTURE &&
                    item->getName()==pbName && item->getParentUUID()==pbFolder) matches.push_back(id);
            }
            if (matches.size()==1 && !gRlvHandler.hasBehaviour(RLV_BHVR_SHOWINV))
                open_inventory_offer(matches,"group_offer");
        }
        else if (gSavedSettings.getBOOL("ShowNewInventory"))''')

change('lltoastgroupnotifypanel.cpp','        mInventoryOffer->forceResponse(IOR_ACCEPT);','''        auto* accepted = mInventoryOffer;
        const bool openable = isAttachmentOpenable(accepted->mType);
        mInventoryOffer = nullptr;
        accepted->forceResponse(IOR_ACCEPT);''')
change('lltoastgroupnotifypanel.cpp','if (!isAttachmentOpenable(mInventoryOffer->mType))','if (!openable)')

# Use the same command IDs as the installer and retain native enable/commit hooks.
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'smartbar'))
from prepare_smartbar import ORDER
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'personal-cat'))
from shell29 import LABELS
entries=', '.join('"'+key+'"' for key in ORDER)
anchor='    // SL-18581: Don\'t show the starter avatar toolbar button for NUX users'
change('lltoolbarview.cpp',anchor,'''    // Restore absent dock commands without clearing account-specific extras.
    auto* pbDock = mToolbars[LLToolBarEnums::TOOLBAR_BOTTOM];
    if (pbDock)
    {
        pbDock->setButtonType(LLToolBarEnums::BTNTYPE_ICONS_ONLY);
        const char* const pbCommands[] = {''' + entries + '''};
        for (const char* name : pbCommands)
        {
            const LLCommandId id{std::string(name)};
            if (hasCommand(id) == LLToolBarEnums::TOOLBAR_NONE)
                addCommandInternal(id, pbDock);
        }
    }
''' + anchor)
anchor='    button_p.overwriteFrom(mButtonParams[mButtonType]);'
labels='\n'.join('        if (pbName == "'+key+'") pbLabel = "'+label+'";'
                 for key,label in zip(ORDER,LABELS) if key!='stop_animations')
change('../llui/lltoolbar.cpp',anchor,anchor+'''
    if (getName() == "toolbar_bottom" && mButtonType == BTNTYPE_ICONS_ONLY)
    {
        const std::string& pbName = commandp->name();
        std::string pbLabel;
''' + labels + '''
        if (!pbLabel.empty())
        {
            button_p.image_overlay = LLUI::getUIImage("PB31Glyph_" + pbName);
            button_p.label = pbLabel;
            button_p.label_selected = pbLabel;
            button_p.pad_bottom = -13;
            button_p.auto_resize = true;
        }
    }''')

# The visible row has independent hit boxes. Resolve the real command on click
# so toolbar reloads never leave stale pointers and native enable checks apply.
anchor='    LLToolBarButton* createButton(const LLCommandId& id);'
change('../llui/lltoolbar.h',anchor,anchor+'''
    void invokePfotenblickAction(const LLCommandId& id)
    {
        auto it = mButtonMap.find(id.uuid());
        if (it != mButtonMap.end() && it->second)
            it->second->onCommit();
    }''')
anchor='    mBottomToolbarPanel = getChild<LLView>("bottom_toolbar_panel");'
change('lltoolbarview.cpp',anchor,anchor+'''
    const char* const pbActions[] = {''' + entries + '''};
    for (const char* key : pbActions)
    {
        const LLCommandId id{std::string(key)};
        getChild<LLButton>(std::string("pb_action_")+key)->setCommitCallback(
            [this,id](LLUICtrl*,const LLSD&) {
                const S32 loc = hasCommand(id);
                if (loc != LLToolBarEnums::TOOLBAR_NONE && mToolbars[loc])
                    mToolbars[loc]->invokePfotenblickAction(id);
            });
    }''')
anchor='    LLRect toolbar_rects[LLToolBarEnums::TOOLBAR_COUNT];'
change('lltoolbarview.cpp',anchor,'''    auto* pbRow = getChild<LLView>("PBActionBar");
    pbRow->setVisible(mShowToolbars);
    const S32 pbWidth = pbRow->getRect().getWidth();
    const char* const pbKeys[] = {''' + entries + '''};
    S32 pbUnits = 0;
    for (const char* key : pbKeys)
    {
        auto* action = pbRow->getChild<LLButton>(std::string("pb_action_")+key);
        const S32 left = pbWidth * pbUnits / 1012;
        pbUnits += std::string(key) == "stop_animations" ? 202 : 90;
        const S32 width = llmax(1, pbWidth * pbUnits / 1012 - left - 2);
        if (action->getRect().mLeft != left+1 || action->getRect().getWidth() != width)
        {
            action->reshape(width,52);
            action->setOrigin(left+1,5);
        }
    }
''' + anchor)
