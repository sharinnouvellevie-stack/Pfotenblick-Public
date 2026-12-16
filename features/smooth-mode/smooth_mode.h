// SPDX-License-Identifier: LGPL-2.1-or-later
#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <optional>
#include <variant>

namespace pfotenblick {
enum class SettingKind { Boolean, Unsigned, Signed, Real };
struct SmoothSetting { const char* name; SettingKind kind; };
enum SmoothKey : std::size_t {
    Tune, Continuous, KeepContinuous, Target, Strategy, SelfImpostor,
    DistanceTuning, ImpostorDistance, MinimumDistance, PreferredDistance,
    AvatarTimeLimit, FullAvatars, DrawDistance, Reflections, SettingCount
};
inline constexpr std::array<SmoothSetting, SettingCount> SmoothSchema{{
    {"AutoTuneFPS", SettingKind::Boolean},
    {"AutoTuneLock", SettingKind::Boolean},
    {"KeepAutoTuneLock", SettingKind::Unsigned},
    {"TargetFPS", SettingKind::Unsigned},
    {"TuningFPSStrategy", SettingKind::Unsigned},
    {"AllowSelfImpostor", SettingKind::Boolean},
    {"AutoTuneImpostorByDistEnabled", SettingKind::Boolean},
    {"AutoTuneImpostorFarAwayDistance", SettingKind::Real},
    {"AutoTuneRenderFarClipMin", SettingKind::Real},
    {"AutoTuneRenderFarClipTarget", SettingKind::Real},
    {"RenderAvatarMaxART", SettingKind::Real},
    {"RenderAvatarMaxNonImpostors", SettingKind::Unsigned},
    {"RenderFarClip", SettingKind::Real},
    {"RenderReflectionDetail", SettingKind::Signed}
}};
using SmoothValue = std::variant<bool, std::uint32_t, std::int32_t, float>;
using SmoothSettings = std::array<SmoothValue, SettingCount>;

inline SmoothSettings smoothPreset(const SmoothSettings& before) {
    auto result = before;
    result[Tune] = true;
    result[Continuous] = true;
    result[KeepContinuous] = std::uint32_t{0};
    result[Target] = std::uint32_t{25}; // A tuning goal, never an FPS guarantee.
    result[Strategy] = std::uint32_t{1}; // Firestorm: scene and avatars.
    result[SelfImpostor] = false;
    result[DistanceTuning] = false;
    const auto distance = std::get<float>(before[DrawDistance]);
    result[MinimumDistance] = std::min(distance, 64.f);
    result[PreferredDistance] = distance;
    // The pinned slider stores log10(microseconds), NOT nanoseconds. Start
    // below the unlimited sentinel so the first tuning step stays gradual.
    const auto unlimited = std::log10(50000.f);
    if (std::get<float>(before[AvatarTimeLimit]) >= unlimited)
        result[AvatarTimeLimit] = std::log10(49999.f);
    return result;
}

// Store flushes pending tuner updates, reads/writes the fixed schema, and
// checkpoints before applying changes. A failed checkpoint never enables it.
template<class Store> class SmoothSession {
public:
    explicit SmoothSession(Store& store) : mStore(store) {}
    bool enabled() const { return mEnabled; }
    bool hasBackup() const { return mBefore.has_value(); }
    bool enable() {
        if (mEnabled) return true; // Repeated clicks must not replace baseline.
        if (mBefore && !finishRestore()) return false;
        mStore.flush();
        const auto before = mStore.read();
        if (!mStore.checkpoint(before)) return false;
        mBefore = before;
        mStore.assign(smoothPreset(before));
        mEnabled = true;
        return true;
    }
    bool disable() {
        if (mEnabled) {
            mStore.assign(*mBefore);
            mEnabled = false;
        }
        return !mBefore || finishRestore();
    }
    bool recover(const SmoothSettings& before) {
        mBefore = before;
        mStore.assign(before);
        mEnabled = false;
        return finishRestore();
    }
private:
    bool finishRestore() {
        // Store must durably save the restored preferences BEFORE removing
        // the crash journal; keep it if either operation fails.
        if (!mStore.checkpoint(std::nullopt)) return false;
        mBefore.reset();
        return true;
    }
    Store& mStore;
    std::optional<SmoothSettings> mBefore;
    bool mEnabled = false;
};
} // namespace pfotenblick
