// SPDX-License-Identifier: LGPL-2.1-or-later
#pragma once
#include "llfloater.h"
#include "lltimer.h"
#include "duplicate_images.h"
#include <functional>
#include <memory>

class LLInventoryPanel;
class LLOutfitGallery;
class LLScrollListCtrl;
class PfotenblickAiShare;

class PfotenblickInventory : public LLFloater {
public:
    explicit PfotenblickInventory(const LLSD& key);
    ~PfotenblickInventory() override;
    bool postBuild() override;
    void onOpen(const LLSD& key) override;
    void onClose(bool app_quitting) override;
    void draw() override;
private:
    bool ready() const;
    void filter();
    void wearOutfit();
    void saveOutfit();
    void scanImages();
    void scanStep();
    void showDuplicatePage();
    void revealDuplicate();
    void previewDuplicate();
    void refreshUploads();
    void openUpload();
    void useSelectedFolder();
    void createUploadFolders();
    void createUploadType(const LLUUID& parent, unsigned slot, unsigned serial);
    void ensureFolder(const LLUUID& parent, const std::string& name, std::function<void(const LLUUID&)> callback);
    bool validFolder(const LLUUID& id) const;
    std::string folderPath(const LLUUID& id) const;
    void status(const std::string& control, const std::string& key);

    LLInventoryPanel* mClothes = nullptr;
    LLOutfitGallery* mGallery = nullptr;
    LLScrollListCtrl* mDuplicates = nullptr;
    LLScrollListCtrl* mUploads = nullptr;
    LLUUID mAccount;
    std::string mGrid;
    bool mGalleryOpened = false;
    bool mWaiting = false;
    bool mScanning = false;
    bool mCreating = false;
    bool mAwaitingSetup = false;
    unsigned mSerial = 0;
    std::size_t mScanPosition = 0;
    std::size_t mPage = 0;
    uuid_vec_t mScanItems;
    pfotenblick::DuplicateImages mIndex;
    std::vector<pfotenblick::DuplicateImage> mRows;
    std::vector<LLUUID> mNewUploadFolders;
    LLTimer mCreateTimer;
    std::unique_ptr<PfotenblickAiShare> mAiShare;
};
