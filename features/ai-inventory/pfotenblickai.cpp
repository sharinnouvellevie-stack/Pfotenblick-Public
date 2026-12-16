// SPDX-License-Identifier: LGPL-2.1-or-later
#include "llviewerprecompiledheaders.h"
#include "pfotenblickai.h"
#include "llagent.h"
#include "llbutton.h"
#include "lldir.h"
#include "llfile.h"
#include "llimagepng.h"
#include "llinventorymodel.h"
#include "llinventorymodelbackgroundfetch.h"
#include "llscrolllistctrl.h"
#include "llscrolllistitem.h"
#include "llsdserialize.h"
#include "lltextbox.h"
#include "lltimer.h"
#include "llviewertexturelist.h"
#include "llviewerinventory.h"
#include "llviewernetwork.h"
#include "llviewerwindow.h"
#include "llweb.h"
#include "llwindow.h"
#include "rlvactions.h"
#include "rlvhandler.h"
#include <fstream>
#include <map>

namespace {
constexpr std::size_t MaxPhotos = 12;
constexpr std::size_t MaxOutfitTexts = 12;

const LLViewerInventoryCategory* shareableOutfit(const LLUUID& id) {
    if (id.isNull()) return nullptr;
    const auto* category = gInventory.getCategory(id);
    const auto outfits = gInventory.findCategoryUUIDForType(LLFolderType::FT_MY_OUTFITS);
    const auto trash = gInventory.findCategoryUUIDForType(LLFolderType::FT_TRASH);
    if (!category || outfits.isNull() || !gInventory.isObjectDescendentOf(id, outfits)
        || (trash.notNull() && gInventory.isObjectDescendentOf(id, trash))) return nullptr;
    return category->getPreferredType() == LLFolderType::FT_OUTFIT
        || (category->getPreferredType() == LLFolderType::FT_NONE && category->getParentUUID() == outfits)
        ? category : nullptr;
}

std::string quoteOutfitName(const std::string& name) {
    std::string result(1, '"');
    for (const unsigned char c : name) {
        if (c < 32 || c == 127) {
            static constexpr char hex[] = "0123456789abcdef";
            result += "\\u00";
            result += hex[c >> 4];
            result += hex[c & 15];
        } else {
            if (c == '"' || c == '\\') result += '\\';
            result += static_cast<char>(c);
        }
    }
    result += '"';
    return result;
}
bool loadedInventory() {
    const auto& fetch = LLInventoryModelBackgroundFetch::instance();
    return fetch.inventoryFetchCompleted() && fetch.isBulkFetchProcessingComplete();
}
bool ownItem(const LLViewerInventoryItem* item) {
    return item && !item->getIsLinkType() && gInventory.isObjectDescendentOf(item->getUUID(), gInventory.getRootFolderID());
}
std::string kind(const LLViewerInventoryItem* item) {
    if (!item) return "";
    if (item->getActualType() == LLAssetType::AT_CLOTHING) return "clothing";
    if (item->getActualType() == LLAssetType::AT_BODYPART) return "bodypart";
    if (item->getActualType() == LLAssetType::AT_OBJECT) return "attachment";
    return "";
}
}

struct PfotenblickAiShare::Job {
    LLSD catalogue;
    LLUUID avatar;
    std::string grid;
    std::string directory;
    std::string snapshot;
    bool collected = false;
    bool cancelled = false;
    int pending = 0;
    LLTimer timer;
    std::vector<LLPointer<LLViewerFetchedTexture>> textures;
};

struct PfotenblickAiShare::Photo {
    std::weak_ptr<Job> job;
    LLUUID outfit;
    std::string filename;
};

PfotenblickAiShare::PfotenblickAiShare(LLFloater* owner, std::function<bool()> ready,
    std::function<std::string(const LLUUID&)> folder_path, std::function<LLUUID()> selected_outfit)
    : mOwner(owner->getHandle()), mReady(std::move(ready)), mFolderPath(std::move(folder_path)), mSelectedOutfit(std::move(selected_outfit)) {
    owner->getChild<LLButton>("ai_mark_photo")->setCommitCallback([this](LLUICtrl*, const LLSD&) { markPhoto(); });
    owner->getChild<LLButton>("ai_remove_photo")->setCommitCallback([this](LLUICtrl*, const LLSD&) { removePhoto(); });
    owner->getChild<LLButton>("ai_sync")->setCommitCallback([this](LLUICtrl*, const LLSD&) { begin(); });
    owner->getChild<LLButton>("ai_open_chat")->setCommitCallback([this](LLUICtrl*, const LLSD&) { openChat(); });
    owner->getChild<LLButton>("ai_mark_text")->setCommitCallback([this](LLUICtrl*, const LLSD&) { markOutfitText(); });
    owner->getChild<LLButton>("ai_remove_text")->setCommitCallback([this](LLUICtrl*, const LLSD&) { removeOutfitText(); });
    owner->getChild<LLButton>("ai_copy_text")->setCommitCallback([this](LLUICtrl*, const LLSD&) { copyOutfitText(); });
    LL_INFOS("Pfotenblick") << "Pfotenblick: local wardrobe export ready" << LL_ENDL;
    LL_INFOS("Pfotenblick") << "Pfotenblick: selected outfit text shortcut ready" << LL_ENDL;
}

PfotenblickAiShare::~PfotenblickAiShare() { close(); }

void PfotenblickAiShare::message(const std::string& key) {
    if (auto* owner = mOwner.get()) owner->getChild<LLTextBox>("ai_status")->setText(owner->getString(key));
}

void PfotenblickAiShare::open() {
    const auto grid = LLGridManager::instance().getGrid();
    if (mAvatar != gAgent.getID() || mGrid != grid) {
        close(); mPhotos.clear(); mOutfitText.clear();
        textMessage("ai_text_default");
        mAvatar = gAgent.getID(); mGrid = grid;
    }
    refreshPhotos();
    refreshOutfitText();
}

void PfotenblickAiShare::close() {
    if (mJob) mJob->cancelled = true;
    LLLoadedCallbackEntry::cleanUpCallbackList(&mCallbacks);
    mJob.reset();
}

void PfotenblickAiShare::refreshPhotos() {
    auto* owner = mOwner.get();
    if (!owner) return;
    auto* list = owner->getChild<LLScrollListCtrl>("ai_photos");
    list->deleteAllItems();
    for (const auto& id : mPhotos) {
        const auto* category = gInventory.getCategory(id);
        if (!category) continue;
        LLSD row; row["id"] = id;
        row["columns"][0]["column"] = "outfit_name";
        row["columns"][0]["value"] = category->getName();
        list->addElement(row);
    }
}

void PfotenblickAiShare::markPhoto() {
    if (!mReady() || mJob || (mProcess && mProcess->isRunning())) return;
    const LLUUID id = mSelectedOutfit();
    if (id.isNull() || !gInventory.getCategory(id)) { message("ai_choose_outfit"); return; }
    if (mPhotos.size() >= MaxPhotos && !mPhotos.count(id)) { message("ai_photo_limit"); return; }
    mPhotos.insert(id); refreshPhotos(); message("ai_photo_marked");
}

void PfotenblickAiShare::removePhoto() {
    auto* owner = mOwner.get();
    if (!owner || mJob || (mProcess && mProcess->isRunning())) return;
    auto* list = owner->getChild<LLScrollListCtrl>("ai_photos");
    if (list->getFirstSelected()) mPhotos.erase(list->getSelectedValue().asUUID());
    refreshPhotos();
}

bool PfotenblickAiShare::outfitTextReady() const {
    return mReady() && mAvatar == gAgent.getID() && mGrid == LLGridManager::instance().getGrid();
}

void PfotenblickAiShare::textMessage(const std::string& key) {
    if (auto* owner = mOwner.get()) owner->getChild<LLTextBox>("ai_text_status")->setText(owner->getString(key));
}

void PfotenblickAiShare::refreshOutfitText() {
    auto* owner = mOwner.get();
    if (!owner) return;
    auto* list = owner->getChild<LLScrollListCtrl>("ai_text_outfits");
    list->deleteAllItems();
    for (const auto& entry : mOutfitText) {
        LLSD row; row["id"] = entry.first;
        row["columns"][0]["column"] = "outfit_name";
        row["columns"][0]["value"] = quoteOutfitName(entry.second);
        list->addElement(row);
    }
}

void PfotenblickAiShare::markOutfitText() {
    if (!outfitTextReady()) return;
    const auto id = mSelectedOutfit();
    const auto* outfit = shareableOutfit(id);
    if (!outfit) { textMessage("ai_text_choose"); return; }
    if (!mOutfitText.count(id) && mOutfitText.size() >= MaxOutfitTexts) {
        textMessage("ai_text_limit"); return;
    }
    mOutfitText[id] = outfit->getName();
    refreshOutfitText();
    textMessage("ai_text_marked");
}

void PfotenblickAiShare::removeOutfitText() {
    auto* owner = mOwner.get();
    if (!owner || !outfitTextReady()) return;
    auto* list = owner->getChild<LLScrollListCtrl>("ai_text_outfits");
    if (list->getFirstSelected()) mOutfitText.erase(list->getSelectedValue().asUUID());
    refreshOutfitText();
    textMessage("ai_text_default");
}

void PfotenblickAiShare::copyOutfitText() {
    auto* owner = mOwner.get();
    if (!owner || !outfitTextReady() || mOutfitText.empty() || !gViewerWindow
        || !gViewerWindow->getWindow()) return;
    std::string draft = owner->getString("ai_text_prefix") + "\n";
    for (const auto& entry : mOutfitText) {
        const auto* outfit = shareableOutfit(entry.first);
        if (!outfit || outfit->getName() != entry.second) {
            textMessage("ai_text_changed");
            return;
        }
        draft += "- " + quoteOutfitName(entry.second) + "\n";
    }
    draft += "\n" + owner->getString("ai_text_question") + " ";
    if (!gViewerWindow->getWindow()->copyTextToClipboard(utf8str_to_wstring(draft))) {
        textMessage("ai_text_clipboard_error");
        return;
    }
    LLWeb::loadURLInternal("https://chatgpt.com/", "pfotenblick_chatgpt");
    textMessage("ai_text_copied");
}

void PfotenblickAiShare::begin() {
    if (!mReady() || mJob || (mProcess && mProcess->isRunning())) return;
    const std::string base = gDirUtilp->getExpandedFilename(LL_PATH_PER_SL_ACCOUNT, "pfotenblick-ai");
    if (base.empty()) { message("ai_export_failed"); return; }
    LLFile::mkdir(base);
    const std::string snapshot = LLUUID::generateNewID().asString();
    const std::string directory = gDirUtilp->add(base, snapshot);
    if (LLFile::mkdir(directory) != 0 || LLFile::mkdir(gDirUtilp->add(directory, "images")) != 0) {
        message("ai_export_failed"); return;
    }
    mJob = std::make_shared<Job>();
    mJob->avatar = gAgent.getID(); mJob->grid = LLGridManager::instance().getGrid();
    mJob->snapshot = snapshot; mJob->directory = directory;
    message("ai_loading");
    LLInventoryModelBackgroundFetch::instance().start(gInventory.getRootFolderID(), true);
}

void PfotenblickAiShare::tick() {
    auto* owner = mOwner.get();
    if (!owner) return;
    const bool ready = mReady() && mAvatar == gAgent.getID() && mGrid == LLGridManager::instance().getGrid();
    if (mJob && (!ready || mJob->avatar != gAgent.getID() || mJob->grid != LLGridManager::instance().getGrid())) {
        close(); message("ai_cancelled");
    }
    if (mJob && !mJob->collected && loadedInventory()) collect();
    if (mJob && mJob->collected && mJob->pending && mJob->timer.getElapsedTimeF32() > 90.f)
        LLLoadedCallbackEntry::cleanUpCallbackList(&mCallbacks);
    if (mJob && mJob->collected && mJob->pending == 0) finish();
    const bool running = mProcess && mProcess->isRunning();
    if (mWasRunning && !running) message("ai_helper_closed");
    mWasRunning = running;
    const bool busy = mJob || running;
    owner->getChild<LLButton>("ai_sync")->setEnabled(ready && !busy);
    owner->getChild<LLButton>("ai_mark_photo")->setEnabled(ready && !busy && mSelectedOutfit().notNull());
    owner->getChild<LLButton>("ai_remove_photo")->setEnabled(ready && !busy && owner->getChild<LLScrollListCtrl>("ai_photos")->getFirstSelected());
    owner->getChild<LLButton>("ai_open_chat")->setEnabled(ready);
    owner->getChild<LLButton>("ai_mark_text")->setEnabled(ready && mSelectedOutfit().notNull());
    owner->getChild<LLButton>("ai_remove_text")->setEnabled(ready && owner->getChild<LLScrollListCtrl>("ai_text_outfits")->getFirstSelected());
    owner->getChild<LLButton>("ai_copy_text")->setEnabled(ready && !mOutfitText.empty());
}

void PfotenblickAiShare::collect() {
    if (!mJob || !mReady()) return;
    auto job = mJob;
    LLInventoryModel::cat_array_t categories;
    LLInventoryModel::item_array_t items;
    gInventory.collectDescendents(gInventory.getRootFolderID(), categories, items, LLInventoryModel::EXCLUDE_TRASH);
    std::map<LLUUID, uuid_vec_t> outfits;
    std::set<LLUUID> outfit_items;
    const LLUUID my_outfits = gInventory.findCategoryUUIDForType(LLFolderType::FT_MY_OUTFITS);
    for (const LLViewerInventoryCategory* category : categories) {
        if (!category || !gInventory.isObjectDescendentOf(category->getUUID(), my_outfits)) continue;
        if (category->getPreferredType() != LLFolderType::FT_OUTFIT &&
            !(category->getPreferredType() == LLFolderType::FT_NONE && category->getParentUUID() == my_outfits)) continue;
        LLInventoryModel::cat_array_t children;
        LLInventoryModel::item_array_t members;
        gInventory.collectDescendents(category->getUUID(), children, members, LLInventoryModel::EXCLUDE_TRASH);
        auto& ids = outfits[category->getUUID()];
        for (LLViewerInventoryItem* member : members) {
            const LLViewerInventoryItem* actual = member->getLinkedItem();
            if (!actual) actual = member;
            if (ownItem(actual) && !kind(actual).empty()) { ids.push_back(actual->getUUID()); outfit_items.insert(actual->getUUID()); }
        }
    }
    LLSD result;
    result["schema"] = 1; result["snapshot_id"] = job->snapshot;
    result["avatar_id"] = job->avatar; result["grid"] = job->grid;
    result["items"] = LLSD::emptyArray(); result["outfits"] = LLSD::emptyArray();
    result["images"] = LLSD::emptyArray(); result["photo_issues"] = LLSD::emptyArray();
    const LLUUID clothing = gInventory.findCategoryUUIDForType(LLFolderType::FT_CLOTHING);
    std::set<LLUUID> included;
    std::map<LLUUID, LLUUID> exportable_images;
    for (const LLViewerInventoryItem* item : items) {
        if (!ownItem(item)) continue;
        if (item->getActualType() == LLAssetType::AT_TEXTURE && item->getAssetUUID().notNull() && item->checkPermissionsSet(PERM_ITEM_UNRESTRICTED))
            exportable_images[item->getAssetUUID()] = item->getUUID();
        const std::string type = kind(item);
        if (type.empty() || (type == "attachment" && !outfit_items.count(item->getUUID()) && !gInventory.isObjectDescendentOf(item->getUUID(), clothing))) continue;
        included.insert(item->getUUID());
        LLSD row;
        row["id"] = item->getUUID(); row["name"] = item->getName();
        row["folder"] = mFolderPath(item->getParentUUID()); row["kind"] = type;
        result["items"].append(row);
    }
    if (included.size() > 150000 || outfits.size() > 10000) { close(); message("ai_too_large"); return; }
    for (const auto& outfit : outfits) {
        const auto* category = gInventory.getCategory(outfit.first);
        if (!category) continue;
        LLSD row; row["id"] = outfit.first; row["name"] = category->getName(); row["items"] = LLSD::emptyArray();
        std::set<LLUUID> unique;
        for (const auto& id : outfit.second) if (included.count(id) && unique.insert(id).second) row["items"].append(id);
        result["outfits"].append(row);
    }
    job->catalogue = result; job->collected = true; job->timer.reset();
    for (const auto& outfit : mPhotos) {
        const auto* category = gInventory.getCategory(outfit);
        LLUUID asset;
        if (category && outfits.count(outfit)) {
            const LLUUID thumbnail = category->getThumbnailUUID();
            if (exportable_images.count(thumbnail)) asset = thumbnail;
            if (asset.isNull()) {
                LLInventoryModel::cat_array_t children;
                LLInventoryModel::item_array_t members;
                gInventory.collectDescendents(outfit, children, members, LLInventoryModel::EXCLUDE_TRASH);
                for (LLViewerInventoryItem* member : members) {
                    const auto* actual = member->getLinkedItem();
                    if (!actual) actual = member;
                    if (actual->getActualType() == LLAssetType::AT_TEXTURE && exportable_images.count(actual->getAssetUUID())) { asset = actual->getAssetUUID(); break; }
                }
            }
        }
        if (asset.isNull() || !RlvActions::canPreviewTextures()) {
            LLSD issue; issue["outfit_id"] = outfit; issue["reason"] = "photo_missing_or_not_exportable";
            job->catalogue["photo_issues"].append(issue); continue;
        }
        auto image = LLViewerTextureManager::getFetchedTexture(asset, FTT_DEFAULT, MIPMAP_TRUE, LLGLTexture::BOOST_PREVIEW, LLViewerTexture::LOD_TEXTURE);
        if (!image) {
            LLSD issue;issue["outfit_id"]=outfit;issue["reason"]="photo_download_failed";
            job->catalogue["photo_issues"].append(issue);continue;
        }
        image->setKnownDrawSize(512, 512); image->forceToSaveRawImage(0);
        job->textures.push_back(image); ++job->pending;
        auto* photo = new Photo{job, outfit, gDirUtilp->add(job->directory, "images", outfit.asString() + ".png")};
        image->setLoadedCallback(photoLoaded, 0, true, false, photo, &mCallbacks);
    }
    message("ai_preparing_images");
}

void PfotenblickAiShare::photoLoaded(bool success, LLViewerFetchedTexture*, LLImageRaw* raw,
    LLImageRaw*, S32, bool final, void* userdata) {
    if (!final && success) return;
    std::unique_ptr<Photo> photo(static_cast<Photo*>(userdata));
    auto job = photo->job.lock();
    if (!job || job->cancelled) return;
    --job->pending;
    bool saved = false;
    if (success && raw && job->avatar == gAgent.getID() && job->grid == LLGridManager::instance().getGrid()
        && RlvActions::canPreviewTextures() && !gRlvHandler.hasBehaviour(RLV_BHVR_SHOWINV)
        && raw->getWidth() > 0 && raw->getHeight() > 0 && static_cast<U64>(raw->getWidth()) * raw->getHeight() <= 16777216) {
        const F32 scale = llmin(1.f, 512.f / llmax(raw->getWidth(), raw->getHeight()));
        LLPointer<LLImageRaw> small = raw->scaled(llmax(1, static_cast<S32>(raw->getWidth() * scale)), llmax(1, static_cast<S32>(raw->getHeight() * scale)));
        LLPointer<LLImagePNG> png = new LLImagePNG;
        saved = small.notNull() && png->encode(small, 0.0) && png->save(photo->filename);
    }
    if (saved) {
        LLSD row; row["outfit_id"] = photo->outfit; row["file"] = "images/" + photo->outfit.asString() + ".png";
        job->catalogue["images"].append(row);
    } else {
        LLSD issue; issue["outfit_id"] = photo->outfit; issue["reason"] = "photo_download_failed";
        job->catalogue["photo_issues"].append(issue);
    }
}

void PfotenblickAiShare::finish() {
    if (!mJob || !mReady()) return;
    auto job = mJob;
    const std::string filename = gDirUtilp->add(job->directory, "catalogue.xml");
    llofstream output(filename.c_str());
    if (!output.is_open() || LLSDSerialize::toPrettyXML(job->catalogue, output) <= 0) { close(); message("ai_export_failed"); return; }
    output.close();
    const std::string executable = gDirUtilp->getExpandedFilename(LL_PATH_EXECUTABLE, "PfotenblickKI.exe");
    if (!LLFile::isfile(executable)) { close(); message("ai_helper_missing"); return; }
    LLProcess::Params params;
    params.executable(executable); params.args.add("--catalogue"); params.args.add(filename);
    params.autokill(false); params.attached(false);
    mProcess = LLProcess::create(params);
    close();
    if (!mProcess) { message("ai_export_failed"); return; }
    mWasRunning = true; message("ai_helper_open");
}

void PfotenblickAiShare::openChat() {
    if (!mReady()) return;
    const std::string prompt = "Bitte lies die von mir angehaengte lokale Outfitdatei. Meine Frage: ";
    const LLWString wide = utf8str_to_wstring(prompt);
    gViewerWindow->getWindow()->copyTextToClipboard(wide);
    LLWeb::loadURLInternal("https://chatgpt.com/", "pfotenblick_chatgpt");
    message("ai_prompt_copied");
}
