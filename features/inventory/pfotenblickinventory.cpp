// SPDX-License-Identifier: LGPL-2.1-or-later
#include "llviewerprecompiledheaders.h"
#include "pfotenblickinventory.h"
#include "pfotenblickai.h"
#include "llagent.h"
#include "llappearancemgr.h"
#include "llbutton.h"
#include "llcombobox.h"
#include "llfloaterreg.h"
#include "llfloatersidepanelcontainer.h"
#include "llfolderview.h"
#include "llfolderviewmodelinventory.h"
#include "llinventorybridge.h"
#include "llinventoryfilter.h"
#include "llinventoryfunctions.h"
#include "llinventorymodel.h"
#include "llinventorymodelbackgroundfetch.h"
#include "llinventorypanel.h"
#include "lllineeditor.h"
#include "lloutfitgallery.h"
#include "llpaneloutfitsinventory.h"
#include "llscrolllistctrl.h"
#include "llscrolllistitem.h"
#include "llstartup.h"
#include "lltextbox.h"
#include "llviewercontrol.h"
#include "llviewerinventory.h"
#include "llviewernetwork.h"
#include "rlvhandler.h"
#include <iterator>

namespace {
constexpr std::size_t PageSize = 200;
bool inventoryLoaded() {
    const auto& fetch = LLInventoryModelBackgroundFetch::instance();
    // Empty queues alone do not imply that in-flight folder replies arrived.
    return fetch.inventoryFetchCompleted() && fetch.isBulkFetchProcessingComplete();
}
struct UploadType { const char* label; const char* setting; const char* folder; LLFolderType::EType type; };
const UploadType Uploads[] = {
    {"images", "TextureUploadFolder", "Bilder", LLFolderType::FT_TEXTURE},
    {"sounds", "SoundUploadFolder", "Audio", LLFolderType::FT_SOUND},
    {"animations", "AnimationUploadFolder", "Animationen", LLFolderType::FT_ANIMATION},
    {"objects", "ModelUploadFolder", "Objekte", LLFolderType::FT_OBJECT},
    {"materials", "PBRUploadFolder", "Materialien", LLFolderType::FT_MATERIAL}
};
void cell(LLSD& row, int column, const char* name, const std::string& value) {
    row["columns"][column]["column"] = name;
    row["columns"][column]["value"] = value;
}
}

PfotenblickInventory::PfotenblickInventory(const LLSD& key) : LLFloater(key) {}
PfotenblickInventory::~PfotenblickInventory() = default;

bool PfotenblickInventory::postBuild() {
    mClothes = getChild<LLInventoryPanel>("clothes_inventory");
    mGallery = getChild<LLOutfitGallery>("outfits_gallery");
    mDuplicates = getChild<LLScrollListCtrl>("duplicates_list");
    mUploads = getChild<LLScrollListCtrl>("uploads_list");
    getChild<LLLineEditor>("wardrobe_search")->setKeystrokeCallback(
        [](LLLineEditor*, void* data) { static_cast<PfotenblickInventory*>(data)->filter(); }, this);
    getChild<LLComboBox>("clothes_kind")->setCommitCallback([this](LLUICtrl*, const LLSD&) { filter(); });
    const auto bind = [this](const char* name, auto action) {
        getChild<LLButton>(name)->setCommitCallback([this, action](LLUICtrl*, const LLSD&) { (this->*action)(); });
    };
    bind("wear_outfit", &PfotenblickInventory::wearOutfit);
    bind("save_outfit", &PfotenblickInventory::saveOutfit);
    bind("scan_images", &PfotenblickInventory::scanImages);
    bind("show_duplicate", &PfotenblickInventory::revealDuplicate);
    bind("preview_duplicate", &PfotenblickInventory::previewDuplicate);
    bind("refresh_uploads", &PfotenblickInventory::refreshUploads);
    bind("open_upload", &PfotenblickInventory::openUpload);
    bind("choose_upload", &PfotenblickInventory::useSelectedFolder);
    bind("create_uploads", &PfotenblickInventory::createUploadFolders);
    getChild<LLButton>("previous_page")->setCommitCallback([this](LLUICtrl*, const LLSD&) {
        if (mPage) { --mPage; showDuplicatePage(); }
    });
    getChild<LLButton>("next_page")->setCommitCallback([this](LLUICtrl*, const LLSD&) {
        if ((mPage + 1) * PageSize < mRows.size()) { ++mPage; showDuplicatePage(); }
    });
    mDuplicates->setDoubleClickCallback([this]() { previewDuplicate(); });
    mUploads->setDoubleClickCallback([this]() { openUpload(); });
    filter();
    mAiShare = std::make_unique<PfotenblickAiShare>(this, [this]() { return ready(); },
        [this](const LLUUID& id) { return folderPath(id); }, [this]() { return mGallery->getSelectedOutfitUUID(); });
    LL_INFOS("Pfotenblick") << "Pfotenblick: wardrobe and inventory helper ready" << LL_ENDL;
    return true;
}

bool PfotenblickInventory::ready() const {
    return LLStartUp::getStartupState() == STATE_STARTED && mAccount.notNull()
        && mAccount == gAgent.getID() && mGrid == LLGridManager::instance().getGrid()
        && gInventory.isInventoryUsable() && !gRlvHandler.hasBehaviour(RLV_BHVR_SHOWINV);
}

void PfotenblickInventory::onOpen(const LLSD& key) {
    if (gRlvHandler.hasBehaviour(RLV_BHVR_SHOWINV)) { closeFloater(); return; }
    LLFloater::onOpen(key);
    const auto account = gAgent.getID();
    const auto grid = LLGridManager::instance().getGrid();
    if (account != mAccount || grid != mGrid) {
        ++mSerial;
        mWaiting = mScanning = mCreating = mAwaitingSetup = false;
        mScanItems.clear(); mIndex.clear(); mRows.clear();
        mDuplicates->deleteAllItems();
        mPage = 0;
    }
    mAccount = account; mGrid = grid;
    if (mAiShare) mAiShare->open();
    status("inventory_status", ready() ? "ready" : "not_ready");
    if (ready()) {
        // The existing gallery owns its normal inventory observers and photos.
        mGallery->onOpen(LLSD());
        mGalleryOpened = true;
        refreshUploads();
    }
}

void PfotenblickInventory::onClose(bool app_quitting) {
    if (mAiShare) mAiShare->close();
    ++mSerial;
    mWaiting = mScanning = mCreating = mAwaitingSetup = false;
    mScanItems.clear(); mIndex.clear();
    LLFloater::onClose(app_quitting);
}

void PfotenblickInventory::draw() {
    if (gRlvHandler.hasBehaviour(RLV_BHVR_SHOWINV)) { closeFloater(); return; }
    const bool active = ready();
    if (mCreating && mCreateTimer.getElapsedTimeF32() > 60.f) {
        ++mSerial; mCreating = false; mNewUploadFolders.clear();
        status("upload_status", "upload_failed");
    }
    if (active && !mGalleryOpened) { mGallery->onOpen(LLSD()); mGalleryOpened = true; }
    if (!active && (mWaiting || mScanning || mCreating || mAwaitingSetup)) {
        ++mSerial;
        mWaiting = mScanning = mCreating = mAwaitingSetup = false;
        mScanItems.clear(); mIndex.clear(); mRows.clear();
        mDuplicates->deleteAllItems();
        status("inventory_status", "not_ready");
    }
    if (active) scanStep();
    if (active && mAwaitingSetup && inventoryLoaded()) {
        mAwaitingSetup = false; createUploadFolders();
    }
    mClothes->setEnabled(active);
    mGallery->setEnabled(active);
    const LLUUID outfit = mGallery->getSelectedOutfitUUID();
    getChild<LLButton>("wear_outfit")->setEnabled(active && outfit.notNull()
        && gInventory.getCategory(outfit) && !LLAppearanceMgr::instance().isOutfitLocked());
    getChild<LLButton>("save_outfit")->setEnabled(active && !LLAppearanceMgr::instance().isOutfitLocked());
    getChild<LLButton>("scan_images")->setEnabled(active && !mWaiting && !mScanning);
    getChild<LLButton>("show_duplicate")->setEnabled(active && mDuplicates->getFirstSelected());
    getChild<LLButton>("preview_duplicate")->setEnabled(active && mDuplicates->getFirstSelected());
    for (const auto* name : {"open_upload", "choose_upload"})
        getChild<LLButton>(name)->setEnabled(active && !mCreating && mUploads->getFirstSelected());
    getChild<LLButton>("create_uploads")->setEnabled(active && !mCreating && !mAwaitingSetup);
    getChild<LLButton>("refresh_uploads")->setEnabled(active && !mCreating);
    if (mAiShare) mAiShare->tick();
    LLFloater::draw();
}

void PfotenblickInventory::filter() {
    const std::string search = getChild<LLLineEditor>("wardrobe_search")->getText();
    const std::string kind = getChild<LLComboBox>("clothes_kind")->getValue().asString();
    U64 types = (1ULL << LLInventoryType::IT_WEARABLE) | (1ULL << LLInventoryType::IT_OBJECT);
    if (kind == "clothing") types = 1ULL << LLInventoryType::IT_WEARABLE;
    if (kind == "attachments") types = 1ULL << LLInventoryType::IT_OBJECT;
    mClothes->setFilterTypes(types);
    mClothes->setFilterSubString(search);
    mClothes->setShowFolderState(LLInventoryFilter::SHOW_NON_EMPTY_FOLDERS);
    mGallery->setFilterSubString(search);
}

void PfotenblickInventory::wearOutfit() {
    const LLUUID id = mGallery->getSelectedOutfitUUID();
    const auto* category = gInventory.getCategory(id);
    if (ready() && category && validFolder(id)
        && !LLAppearanceMgr::instance().isOutfitLocked()) mGallery->wearSelectedOutfit();
}

void PfotenblickInventory::saveOutfit() {
    if (!ready() || LLAppearanceMgr::instance().isOutfitLocked()) return;
    LLFloaterSidePanelContainer::showPanel("appearance", "panel_outfits_inventory", LLSD());
    if (auto* panel = LLPanelOutfitsInventory::findInstance()) panel->saveOutfit(true);
}

void PfotenblickInventory::status(const std::string& control, const std::string& key) {
    getChild<LLTextBox>(control)->setText(getString(key));
}

std::string PfotenblickInventory::folderPath(const LLUUID& id) const {
    std::vector<std::string> parts;
    LLUUID current = id;
    std::set<LLUUID> seen;
    for (unsigned depth = 0; depth < 128 && current.notNull() && seen.insert(current).second; ++depth) {
        const auto* folder = gInventory.getCategory(current);
        if (!folder || current == gInventory.getRootFolderID()) break;
        parts.push_back(folder->getName());
        current = folder->getParentUUID();
    }
    std::string result;
    for (auto i = parts.rbegin(); i != parts.rend(); ++i) { if (!result.empty()) result += " / "; result += *i; }
    return result.empty() ? getString("my_inventory") : result;
}

void PfotenblickInventory::scanImages() {
    if (!ready()) return;
    mRows.clear(); mScanItems.clear(); mIndex.clear(); mDuplicates->deleteAllItems(); mPage = 0;
    mWaiting = true; mScanning = false;
    status("duplicate_status", "loading_images");
    LLInventoryModelBackgroundFetch::instance().start(gInventory.getRootFolderID(), true);
    showDuplicatePage();
}

void PfotenblickInventory::scanStep() {
    if (mWaiting) {
        if (!inventoryLoaded()) return;
        LLInventoryModel::cat_array_t categories;
        LLInventoryModel::item_array_t items;
        gInventory.collectDescendents(gInventory.getRootFolderID(), categories, items, LLInventoryModel::EXCLUDE_TRASH);
        for (const LLViewerInventoryItem* item : items) {
            if (item && !item->getIsLinkType() && item->getActualType() == LLAssetType::AT_TEXTURE)
                mScanItems.push_back(item->getUUID());
        }
        mWaiting = false; mScanning = true; mScanPosition = 0;
        status("duplicate_status", "checking_images");
    }
    if (!mScanning) return;
    const LLUUID trash = gInventory.findCategoryUUIDForType(LLFolderType::FT_TRASH);
    const auto end = std::min(mScanPosition + 500, mScanItems.size());
    for (; mScanPosition < end; ++mScanPosition) {
        const auto* item = gInventory.getItem(mScanItems[mScanPosition]);
        if (!item || item->getIsLinkType() || item->getActualType() != LLAssetType::AT_TEXTURE
            || gInventory.isObjectDescendentOf(item->getUUID(), trash)) continue;
        mIndex.add({item->getUUID().asString(), item->getAssetUUID().asString(), item->getName(), folderPath(item->getParentUUID())});
    }
    if (mScanPosition < mScanItems.size()) return;
    mRows = mIndex.rows();
    LLStringUtil::format_map_t args;
    args["[GROUPS]"] = std::to_string(mIndex.groups());
    args["[ITEMS]"] = std::to_string(mRows.size());
    getChild<LLTextBox>("duplicate_status")->setText(getString(mRows.empty() ? "no_duplicates" : "duplicates_found", args));
    mScanning = false; mScanItems.clear(); mIndex.clear();
    showDuplicatePage();
}

void PfotenblickInventory::showDuplicatePage() {
    mDuplicates->deleteAllItems();
    const std::size_t pages = std::max<std::size_t>(1, (mRows.size() + PageSize - 1) / PageSize);
    mPage = std::min(mPage, pages - 1);
    for (auto i = mPage * PageSize; i < std::min((mPage + 1) * PageSize, mRows.size()); ++i) {
        LLSD row; row["id"] = LLUUID(mRows[i].image.item);
        cell(row, 0, "image_name", mRows[i].image.name);
        cell(row, 1, "folder", mRows[i].image.folder);
        cell(row, 2, "copies", std::to_string(mRows[i].copies));
        mDuplicates->addElement(row);
    }
    LLStringUtil::format_map_t args;
    args["[PAGE]"] = std::to_string(mPage + 1); args["[PAGES]"] = std::to_string(pages);
    getChild<LLTextBox>("page_status")->setText(getString("page", args));
    getChild<LLButton>("previous_page")->setEnabled(mPage > 0);
    getChild<LLButton>("next_page")->setEnabled(mPage + 1 < pages);
}

void PfotenblickInventory::revealDuplicate() {
    if (!ready() || !mDuplicates->getFirstSelected()) return;
    const LLUUID id = mDuplicates->getSelectedValue().asUUID();
    if (gInventory.getItem(id)) LLInventoryPanel::openInventoryPanelAndSetSelection(true, id, true, true, true);
}

void PfotenblickInventory::previewDuplicate() {
    if (!ready() || !mDuplicates->getFirstSelected()) return;
    const LLUUID id = mDuplicates->getSelectedValue().asUUID();
    if (const auto* item = gInventory.getItem(id)) LLInvFVBridgeAction::doAction(item->getType(), id, &gInventory);
}

bool PfotenblickInventory::validFolder(const LLUUID& id) const {
    const auto* folder = gInventory.getCategory(id);
    const LLUUID trash = gInventory.findCategoryUUIDForType(LLFolderType::FT_TRASH);
    return folder && folder->getPreferredType() != LLFolderType::FT_TRASH
        && (id == gInventory.getRootFolderID() || gInventory.isObjectDescendentOf(id, gInventory.getRootFolderID()))
        && !gInventory.isObjectDescendentOf(id, trash);
}

void PfotenblickInventory::refreshUploads() {
    if (!ready()) return;
    const LLSD selection = mUploads->getSelectedValue();
    mUploads->deleteAllItems();
    for (unsigned i = 0; i < std::size(Uploads); ++i) {
        const LLUUID id = gInventory.findUserDefinedCategoryUUIDForType(Uploads[i].type);
        LLSD row; row["id"] = static_cast<S32>(i);
        cell(row, 0, "upload_type", getString(Uploads[i].label));
        cell(row, 1, "upload_folder", validFolder(id) ? folderPath(id) : getString("folder_unavailable"));
        mUploads->addElement(row);
    }
    mUploads->setValue(selection.isUndefined() ? LLSD(0) : selection);
}

void PfotenblickInventory::openUpload() {
    if (!ready() || !mUploads->getFirstSelected()) return;
    const auto slot = mUploads->getSelectedValue().asInteger();
    if (slot < 0 || slot >= static_cast<S32>(std::size(Uploads))) return;
    const LLUUID id = gInventory.findUserDefinedCategoryUUIDForType(Uploads[slot].type);
    if (validFolder(id)) LLInventoryPanel::openInventoryPanelAndSetSelection(true, id, true, true, true);
}

void PfotenblickInventory::useSelectedFolder() {
    if (!ready() || mCreating || !mUploads->getFirstSelected()) return;
    const auto slot = mUploads->getSelectedValue().asInteger();
    auto* panel = LLInventoryPanel::getActiveInventoryPanel(false, true);
    if (slot < 0 || slot >= static_cast<S32>(std::size(Uploads)) || !panel) {
        status("upload_status", "choose_folder"); return;
    }
    const auto items = panel->getSelectedItems();
    if (items.size() != 1) { status("upload_status", "choose_folder"); return; }
    auto* model = dynamic_cast<LLFolderViewModelItemInventory*>((*items.begin())->getViewModelItem());
    if (!model || !validFolder(model->getUUID())) { status("upload_status", "choose_folder"); return; }
    gSavedPerAccountSettings.setString(Uploads[slot].setting, model->getUUID().asString());
    refreshUploads(); status("upload_status", "upload_saved");
}

void PfotenblickInventory::ensureFolder(const LLUUID& parent, const std::string& name,
                                       std::function<void(const LLUUID&)> callback) {
    LLInventoryModel::cat_array_t* categories = nullptr;
    LLInventoryModel::item_array_t* items = nullptr;
    gInventory.getDirectDescendentsOf(parent, categories, items);
    if (categories) for (const LLViewerInventoryCategory* folder : *categories) {
        if (folder && folder->getName() == name && folder->getPreferredType() == LLFolderType::FT_NONE) {
            callback(folder->getUUID()); return;
        }
    }
    gInventory.createNewCategory(parent, LLFolderType::FT_NONE, name, std::move(callback));
}

void PfotenblickInventory::createUploadFolders() {
    if (!ready() || mCreating) return;
    // Fetch first so existing folders are reused instead of duplicated.
    if (!inventoryLoaded()) {
        mAwaitingSetup = true;
        LLInventoryModelBackgroundFetch::instance().start(gInventory.getRootFolderID(), true);
        status("upload_status", "loading_uploads"); return;
    }
    mCreating = true;
    mNewUploadFolders.clear(); mCreateTimer.reset();
    const auto serial = ++mSerial;
    status("upload_status", "creating_uploads");
    const auto handle = getDerivedHandle<PfotenblickInventory>();
    ensureFolder(gInventory.getRootFolderID(), "Pfotenblick Uploads", [handle, serial](const LLUUID& id) {
        auto* self = handle.get();
        if (!self || !self->ready() || self->mSerial != serial) return;
        if (!self->validFolder(id)) { self->mCreating = false; self->status("upload_status", "upload_failed"); return; }
        self->createUploadType(id, 0, serial);
    });
}

void PfotenblickInventory::createUploadType(const LLUUID& parent, unsigned slot, unsigned serial) {
    if (!ready() || serial != mSerial || !validFolder(parent)) return;
    if (slot == std::size(Uploads)) {
        for (unsigned i = 0; i < std::size(Uploads); ++i)
            gSavedPerAccountSettings.setString(Uploads[i].setting, mNewUploadFolders[i].asString());
        mNewUploadFolders.clear();
        mCreating = false; refreshUploads(); status("upload_status", "uploads_created"); return;
    }
    const auto handle = getDerivedHandle<PfotenblickInventory>();
    ensureFolder(parent, Uploads[slot].folder, [handle, parent, slot, serial](const LLUUID& id) {
        auto* self = handle.get();
        if (!self || !self->ready() || self->mSerial != serial) return;
        if (!self->validFolder(id)) { self->mCreating = false; self->status("upload_status", "upload_failed"); return; }
        self->mNewUploadFolders.push_back(id);
        self->createUploadType(parent, slot + 1, serial);
    });
}
