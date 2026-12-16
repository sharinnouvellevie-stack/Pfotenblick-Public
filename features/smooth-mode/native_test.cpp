// SPDX-License-Identifier: LGPL-2.1-or-later
#include "smooth_mode.h"
#include <atomic>
#include <iostream>
#include <map>
#include <stdexcept>
#include <string>
#include <type_traits>
using namespace pfotenblick;
using U32 = std::uint32_t;
using S32 = std::int32_t;
using U64 = std::uint64_t;
using F32 = float;
struct LLSD {};
U32 gFrameCount = 100;
void assert_main_thread() {}
void notify(const std::string&);

struct Controls {
    std::map<std::string, SmoothValue> data;
    bool getBOOL(const std::string& key) const { return std::get<bool>(data.at(key)); }
    U32 getU32(const std::string& key) const { return std::get<U32>(data.at(key)); }
    S32 getS32(const std::string& key) const { return std::get<S32>(data.at(key)); }
    F32 getF32(const std::string& key) const { return std::get<F32>(data.at(key)); }
    template<class T> void put(const std::string& key, T value) {
        SmoothValue next(value);
        if (data.at(key) != next) { data[key] = next; notify(key); }
    }
    void setBOOL(const std::string& key, bool v) { put(key,v); }
    void setU32(const std::string& key, U32 v) { put(key,v); }
    void setS32(const std::string& key, S32 v) { put(key,v); }
    void setF32(const std::string& key, F32 v) { put(key,v); }
} gSavedSettings;
struct Window { S32 refresh = 60; S32 getRefreshRate() const { return refresh; } };
struct ViewerWindow { Window window; Window* getWindow() { return &window; } } viewerWindow;
ViewerWindow* gViewerWindow = &viewerWindow;
namespace LLPerfStats {
constexpr U64 ART_UNLIMITED_NANOS = 50000000;
std::atomic<U64> renderAvatarMaxART_ns{0};
bool belowTargetFPS = false;
U32 lastGlobalPrefChange = 0;
#include "tunables.inc"
Tunables tunables;
#include "tunables_methods.inc"
}
#include "callbacks.inc"
void notify(const std::string& key) {
    if (key == "AutoTuneLock") handleAutoTuneLockChanged(LLSD{});
    if (key == "AutoTuneFPS") handleAutoTuneFPSChanged(LLSD{});
    if (key == "RenderAvatarMaxART") handleRenderAvatarMaxARTChanged(LLSD{});
    if (key == "TargetFPS") handleTargetFPSChanged(LLSD{});
}
void require(bool ok, const char* message) { if (!ok) throw std::runtime_error(message); }

struct Store {
    bool canStart = true, canFinish = true;
    int starts = 0, finishes = 0;
    std::optional<SmoothSettings> journal;
    // These are the exact production read/write methods, not test copies.
#include "adapter.inc"
    bool checkpoint(const std::optional<SmoothSettings>& before) {
        if (before) {
            ++starts;
            if (!canStart) return false;
            journal = before;
        } else {
            ++finishes;
            if (!canFinish) return false;
            journal.reset();
        }
        return true;
    }
};

SmoothSettings initial() {
    return {true, false, U32{1}, U32{37}, U32{2}, true, true, 80.f,
            32.f, 256.f, 4.699f, U32{17}, 32.f, S32{2}};
}
void load(const SmoothSettings& settings) {
    gSavedSettings.data.clear();
    for (std::size_t i=0;i<settings.size();++i) gSavedSettings.data[SmoothSchema[i].name]=settings[i];
    LLPerfStats::tunables.resetChanges();
    LLPerfStats::tunables.vsyncEnabled = false;
    LLPerfStats::tunables.updateRenderCostLimitFromSettings();
}

int main() {
    const auto original = initial();
    load(original);
    Store store;
    SmoothSession<Store> session(store);
    require(session.disable() && store.finishes==0, "Inactive toggle wrote preferences");
    // Flush real pending tunables before capturing the original baseline.
    LLPerfStats::tunables.updateNonImposters(9);
    auto expected = original;
    expected[FullAvatars] = U32{9};
    require(session.enable() && session.enabled(), "Enable failed");
    require(store.journal == expected, "Pending tuner update was omitted from backup");
    require(!gSavedSettings.getBOOL("AllowSelfImpostor"), "Own avatar is not protected");
    require(gSavedSettings.getF32("AutoTuneRenderFarClipMin")==32.f, "Existing 32m distance was increased");
    require(gSavedSettings.getF32("RenderFarClip")==32.f, "Enabling abruptly changed draw distance");
    require(LLPerfStats::renderAvatarMaxART_ns > 49000000 && LLPerfStats::renderAvatarMaxART_ns < 50000000,
            "Unlimited slider was initialized using nanoseconds instead of microseconds");
    // Actual Firestorm callbacks/queued updates run while the mode is active.
    LLPerfStats::tunables.updateFarClip(16.f);
    LLPerfStats::tunables.updateNonImposters(3);
    LLPerfStats::tunables.updateUserARTCutoffSlider(3.f);
    LLPerfStats::tunables.applyUpdates();
    require(session.enable() && store.starts==1 && store.journal==expected,
            "Repeated enable replaced the original baseline");
    // An update queued just before clicking off must not reapply next frame.
    LLPerfStats::tunables.updateFarClip(12.f);
    LLPerfStats::tunables.updateUserAutoTuneLock(true);
    require(session.disable() && !session.enabled(), "Disable failed");
    LLPerfStats::tunables.applyUpdates();
    require(store.read()==expected && !store.journal, "Settings did not exactly return after off");
    require(gSavedSettings.getBOOL("AutoTuneFPS") && !gSavedSettings.getBOOL("AutoTuneLock"),
            "Callback side effects lost original Start/Continuous combination");
    require(LLPerfStats::renderAvatarMaxART_ns==0, "Original unlimited ART state was not restored");

    load(original);
    Store failed; failed.canStart=false;
    SmoothSession<Store> noBackup(failed);
    require(!noBackup.enable() && !noBackup.enabled() && failed.read()==original,
            "Mode modified settings without a durable backup");

    load(original);
    Store pending;
    SmoothSession<Store> pendingSession(pending);
    require(pendingSession.enable(), "Could not start pending-save test");
    pending.canFinish=false;
    require(!pendingSession.disable() && !pendingSession.enabled() && pendingSession.hasBackup(),
            "Failed restore commit lost its recoverable journal");
    require(pending.read()==original, "Save failure prevented in-memory restoration");
    pending.canFinish=true;
    gSavedSettings.setU32("TargetFPS",44);
    auto afterManualChange=pending.read();
    require(pendingSession.enable() && pending.journal==afterManualChange,
            "Retry overwrote user's edits after turning the mode off");
    require(pendingSession.disable() && pending.read()==afterManualChange, "Retry baseline lost");

    load(smoothPreset(original));
    Store recovered; recovered.journal=original;
    SmoothSession<Store> afterCrash(recovered);
    require(afterCrash.recover(original) && recovered.read()==original && !recovered.journal,
            "Crash recovery did not restore the journaled settings");

    auto large=original;large[DrawDistance]=256.f;large[AvatarTimeLimit]=3.5f;
    auto preset=smoothPreset(large);
    require(std::get<float>(preset[MinimumDistance])==64.f && std::get<float>(preset[PreferredDistance])==256.f,
            "Draw-distance tuning is not bounded by the previous preference");
    require(std::get<float>(preset[AvatarTimeLimit])==3.5f, "Preset relaxed an existing avatar-time cap");

    load(original);viewerWindow.window.refresh=20;LLPerfStats::tunables.vsyncEnabled=true;
    Store limited;
    SmoothSession<Store> limitedSession(limited);
    // Choose a valid original target for the user's existing VSync cap.
    gSavedSettings.setU32("TargetFPS",20);auto cappedOriginal=limited.read();
    require(limitedSession.enable() && gSavedSettings.getU32("TargetFPS")==20,
            "Mode ignored native VSync target clamping");
    require(limitedSession.disable() && limited.read()==cappedOriginal, "Capped target was not restored");
    std::cout << "Native callbacks and reversible state passed: queued updates, repeated clicks, exact restoration, "
                 "unlimited slider, persistence failures, crash recovery, low draw distance and VSync.\n";
}
