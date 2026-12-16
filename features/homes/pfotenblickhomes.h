// SPDX-License-Identifier: LGPL-2.1-or-later
#ifndef PFOTENBLICK_HOMES_H
#define PFOTENBLICK_HOMES_H
#include "llfloater.h"
#include "lltimer.h"
#include "home_slots.h"
class PfotenblickHomes final : public LLFloater {
public:
    explicit PfotenblickHomes(const LLSD& key);
    bool postBuild() override;
    void onOpen(const LLSD& key) override;
    void onClose(bool app_quitting) override;
    void draw() override;
private:
    bool ready() const;
    bool persist();
    void refresh();
    void renameHome(int slot);
    void saveHome(int slot);
    void clearHome(int slot);
    void travelHome(int slot);
    void status(const std::string& key);
    pfotenblick::HomeSlots mHomes;
    std::string mGrid;
    LLUUID mAccount;
    bool mWritable = false;
    bool mPending = false;
    bool mShowLocation = true;
    unsigned mRequestSerial = 0;
    LLTimer mRequestTimer;
};
#endif
