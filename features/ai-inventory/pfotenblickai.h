// SPDX-License-Identifier: LGPL-2.1-or-later
#pragma once
#include "llfloater.h"
#include "llprocess.h"
#include "llviewertexture.h"
#include <functional>
#include <memory>
#include <map>
#include <set>

class PfotenblickAiShare {
public:
    PfotenblickAiShare(LLFloater* owner, std::function<bool()> ready,
                       std::function<std::string(const LLUUID&)> folder_path,
                       std::function<LLUUID()> selected_outfit);
    ~PfotenblickAiShare();
    void open();
    void close();
    void tick();
private:
    struct Job;
    struct Photo;
    void markPhoto();
    void removePhoto();
    void refreshPhotos();
    void markOutfitText();
    void removeOutfitText();
    void refreshOutfitText();
    void copyOutfitText();
    bool outfitTextReady() const;
    void textMessage(const std::string& key);
    void begin();
    void collect();
    void finish();
    void openChat();
    void message(const std::string& key);
    static void photoLoaded(bool success, LLViewerFetchedTexture* texture, LLImageRaw* raw,
                            LLImageRaw* aux, S32 discard, bool final, void* userdata);
    LLHandle<LLFloater> mOwner;
    std::function<bool()> mReady;
    std::function<std::string(const LLUUID&)> mFolderPath;
    std::function<LLUUID()> mSelectedOutfit;
    LLUUID mAvatar;
    std::string mGrid;
    std::set<LLUUID> mPhotos;
    std::map<LLUUID, std::string> mOutfitText;
    std::shared_ptr<Job> mJob;
    LLLoadedCallbackEntry::source_callback_list_t mCallbacks;
    LLProcessPtr mProcess;
    bool mWasRunning = false;
};
