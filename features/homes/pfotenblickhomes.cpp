// SPDX-License-Identifier: LGPL-2.1-or-later
#include "llviewerprecompiledheaders.h"
#include "pfotenblickhomes.h"
#include "llagent.h"
#include "llbutton.h"
#include "lllineeditor.h"
#include "llregionhandle.h"
#include "llslurl.h"
#include "llstartup.h"
#include "lltextbox.h"
#include "llviewercontrol.h"
#include "llviewernetwork.h"
#include "llviewerregion.h"
#include "llworldmapmessage.h"
#include "rlvactions.h"

namespace {
constexpr char Setting[] = "PfotenblickHomes";
std::string child(const char* prefix, int slot) { return std::string(prefix) + std::to_string(slot + 1); }
}
PfotenblickHomes::PfotenblickHomes(const LLSD& key) : LLFloater(key) {}

bool PfotenblickHomes::postBuild() {
    for (int i=0; i<pfotenblick::HomeCount; ++i) {
        getChild<LLLineEditor>(child("name_",i))->setCommitCallback([this,i](LLUICtrl*, const LLSD&){ renameHome(i); });
        getChild<LLButton>(child("save_",i))->setCommitCallback([this,i](LLUICtrl*, const LLSD&){ saveHome(i); });
        getChild<LLButton>(child("travel_",i))->setCommitCallback([this,i](LLUICtrl*, const LLSD&){ travelHome(i); });
        getChild<LLButton>(child("clear_",i))->setCommitCallback([this,i](LLUICtrl*, const LLSD&){ clearHome(i); });
    }
    LL_INFOS("Pfotenblick") << "Pfotenblick: three-home destinations ready" << LL_ENDL;
    return true;
}

bool PfotenblickHomes::ready() const {
    return mWritable && LLStartUp::getStartupState() == STATE_STARTED && gAgent.getRegion()
        && mAccount.notNull() && mAccount == gAgent.getID() && mGrid == LLGridManager::instance().getGrid();
}

void PfotenblickHomes::onOpen(const LLSD& key) {
    LLFloater::onOpen(key);
    mAccount = gAgent.getID();
    mGrid = LLGridManager::instance().getGrid();
    mHomes = pfotenblick::HomeSlots{};
    mPending = false;
    ++mRequestSerial;
    const LLSD data = gSavedPerAccountSettings.getLLSD(Setting);
    mWritable = data.isUndefined() || (data.isMap()
        && (!data.has("version") || (data["version"].isInteger() && data["version"].asInteger()==1))
        && (!data.has("grids") || data["grids"].isMap()));
    const LLSD slots = data["grids"][mGrid];
    if (slots.isArray()) {
        for (int i=0; i<pfotenblick::HomeCount && i<slots.size(); ++i) {
            const LLSD row = slots[i];
            if (!row.isMap()) continue;
            if (row["name"].isString()) mHomes.rename(i,row["name"].asString());
            if (!row["region"].isString() || !row["position"].isArray() || row["position"].size()!=3) continue;
            bool numeric = true;
            for (int axis=0;axis<3;++axis) numeric = numeric && (row["position"][axis].isReal() || row["position"][axis].isInteger());
            if (!numeric) continue;
            pfotenblick::Home home{mHomes.at(i).name,mGrid,row["region"].asString(),
                {row["position"][0].asReal(),row["position"][1].asReal(),row["position"][2].asReal()}};
            mHomes.save(i,home);
        }
    }
    for (int i=0;i<pfotenblick::HomeCount;++i) {
        if (mHomes.at(i).name.empty()) mHomes.rename(i,getString("home_prefix")+" "+std::to_string(i+1));
        getChild<LLLineEditor>(child("name_",i))->setText(mHomes.at(i).name);
    }
    mShowLocation = RlvActions::canShowLocation();
    refresh();
    status(!mWritable?"data_invalid":ready()?"instructions":"not_ready");
}

void PfotenblickHomes::onClose(bool app_quitting) {
    ++mRequestSerial;
    mPending = false;
    LLFloater::onClose(app_quitting);
}

bool PfotenblickHomes::persist() {
    if (!ready()) return false;
    LLSD data = gSavedPerAccountSettings.getLLSD(Setting);
    if (!data.isMap()) data = LLSD::emptyMap();
    data["version"] = 1;
    LLSD slots = LLSD::emptyArray();
    for (int i=0;i<pfotenblick::HomeCount;++i) {
        const auto& home = mHomes.at(i);
        LLSD row = LLSD::emptyMap();
        row["name"] = home.name;
        if (home.valid()) {
            row["region"] = home.region;
            row["position"] = LLSD::emptyArray();
            for (double value : home.position) row["position"].append(value);
        }
        slots.append(row);
    }
    data["grids"][mGrid] = slots;
    gSavedPerAccountSettings.setLLSD(Setting,data);
    const std::string filename = gSavedSettings.getString("PerAccountSettingsFile");
    return !filename.empty() && gSavedPerAccountSettings.saveToFile(filename,true)>0;
}

void PfotenblickHomes::status(const std::string& key) { getChild<LLTextBox>("status")->setText(getString(key)); }

void PfotenblickHomes::renameHome(int slot) {
    if (!ready()) return;
    std::string name = getChild<LLLineEditor>(child("name_",slot))->getText();
    LLStringUtil::trim(name);
    if (name.empty()) name=getString("home_prefix")+" "+std::to_string(slot+1);
    mHomes.rename(slot,name);
    getChild<LLLineEditor>(child("name_",slot))->setText(name);
    status(persist()?"renamed":"save_failed");
}

void PfotenblickHomes::saveHome(int slot) {
    if (!ready() || mPending || !RlvActions::canShowLocation()) return;
    const LLVector3 position = gAgent.getPositionAgent();
    pfotenblick::Home home{getChild<LLLineEditor>(child("name_",slot))->getText(),mGrid,gAgent.getRegion()->getName(),
        {position.mV[VX],position.mV[VY],position.mV[VZ]}};
    LLStringUtil::trim(home.name);
    if (home.name.empty()) home.name=getString("home_prefix")+" "+std::to_string(slot+1);
    if (!mHomes.save(slot,home)) { status("invalid_location"); return; }
    status(persist()?"saved":"save_failed");
    refresh();
}

void PfotenblickHomes::clearHome(int slot) {
    if (!ready() || mPending) return;
    mHomes.clear(slot);
    status(persist()?"cleared":"save_failed");
    refresh();
}

void PfotenblickHomes::travelHome(int slot) {
    if (!ready() || mPending || gAgent.getTeleportState()!=LLAgent::TELEPORT_NONE) return;
    const auto home = mHomes.at(slot);
    if (!home.available(mGrid)) return;
    const LLVector3 position(static_cast<F32>(home.position[0]),static_cast<F32>(home.position[1]),static_cast<F32>(home.position[2]));
    const LLSLURL destination(mGrid,home.region,position);
    if (destination.getType()!=LLSLURL::LOCATION) { status("invalid_location"); return; }
    mPending = true;
    mRequestTimer.reset();
    const unsigned serial = ++mRequestSerial;
    const auto handle = getDerivedHandle<PfotenblickHomes>();
    const LLUUID account = mAccount;
    const std::string grid = mGrid;
    status("travelling");
    LLWorldMapMessage::instance().sendNamedRegionRequest(home.region,
        [handle,serial,account,grid,position](U64 region_handle,const std::string&,const LLUUID&,bool) {
            auto* floater=handle.get();
            if (!floater || !floater->mPending || floater->mRequestSerial!=serial) return;
            floater->mPending=false;
            if (!floater->ready() || gAgent.getID()!=account || LLGridManager::instance().getGrid()!=grid || !region_handle) {
                floater->status("not_ready"); return;
            }
            // Use Firestorm's normal location teleport; its access, maturity and
            // RLVa checks continue to apply. Resolve by region name each time.
            gAgent.teleportViaLocation(from_region_handle(region_handle)+LLVector3d(position));
        },destination.getSLURLString(),true);
    refresh();
}

void PfotenblickHomes::refresh() {
    for (int i=0;i<pfotenblick::HomeCount;++i) {
        const auto& home=mHomes.at(i);
        auto* location=getChild<LLTextBox>(child("location_",i));
        std::string value=getString("empty");
        if (home.valid()) {
            if (mShowLocation) {
                const LLSLURL destination(mGrid,home.region,LLVector3(static_cast<F32>(home.position[0]),static_cast<F32>(home.position[1]),static_cast<F32>(home.position[2])));
                value=destination.getLocationString();
            } else value=getString("hidden");
        }
        location->setText(value);
        location->setToolTip(value);
    }
}

void PfotenblickHomes::draw() {
    if (mPending && mRequestTimer.getElapsedTimeF32()>20.f) {
        mPending=false; ++mRequestSerial; status("region_unavailable");
    }
    const bool show=RlvActions::canShowLocation();
    if (show!=mShowLocation) { mShowLocation=show; refresh(); }
    const bool enabled=ready() && !mPending;
    for (int i=0;i<pfotenblick::HomeCount;++i) {
        getChild<LLLineEditor>(child("name_",i))->setEnabled(enabled);
        getChild<LLButton>(child("save_",i))->setEnabled(enabled && show);
        getChild<LLButton>(child("travel_",i))->setEnabled(enabled && mHomes.at(i).available(mGrid) && gAgent.getTeleportState()==LLAgent::TELEPORT_NONE);
        getChild<LLButton>(child("clear_",i))->setEnabled(enabled && mHomes.at(i).valid());
    }
    LLFloater::draw();
}
