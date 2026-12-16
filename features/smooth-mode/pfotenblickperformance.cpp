// SPDX-License-Identifier: LGPL-2.1-or-later
#include "llviewerprecompiledheaders.h"
#include "pfotenblickperformance.h"
#include "smooth_mode.h"
#include "atomic_file.h"
#include "llappviewer.h"
#include "llnotificationsutil.h"
#include "llperfstats.h"
#include "llsdserialize.h"
#include "llviewercontrol.h"
#include "llvoavatar.h"
#include <boost/signals2/connection.hpp>
#include <filesystem>
#include <fstream>
#include <type_traits>

namespace pfotenblick {
namespace {
constexpr const char* Active = "PfotenblickSmoothModeActive";
boost::signals2::scoped_connection sConnection;
bool sChanging = false;
bool sBlockedJournal = false;
bool sRecoveryWarning = false;

bool parseDocument(const std::filesystem::path& path, LLSD& document) {
    std::ifstream input(path, std::ios::binary);
    return input && LLSDSerialize::fromXML(document, input) != LLSDParser::PARSE_FAILURE && document.isMap();
}

LLSD encode(const SmoothSettings& values) {
    LLSD output = LLSD::emptyMap();
    for (std::size_t i = 0; i < SmoothSchema.size(); ++i) {
        std::visit([&](auto value) {
            using Value = decltype(value);
            if constexpr (std::is_integral_v<Value> && !std::is_same_v<Value, bool>)
                output[SmoothSchema[i].name] = static_cast<LLSD::Integer>(value);
            else output[SmoothSchema[i].name] = value;
        }, values[i]);
    }
    return output;
}

bool decode(const LLSD& document, SmoothSettings& values) {
    if (!document.isMap() || static_cast<std::size_t>(document.size()) != SmoothSchema.size()) return false;
    for (std::size_t i = 0; i < SmoothSchema.size(); ++i) {
        const auto& spec = SmoothSchema[i];
        if (!document.has(spec.name)) return false;
        const auto& value = document[spec.name];
        switch (spec.kind) {
        case SettingKind::Boolean:
            if (!value.isBoolean()) return false;
            values[i] = value.asBoolean(); break;
        case SettingKind::Unsigned:
            if (!value.isInteger() || value.asInteger() < 0) return false;
            values[i] = static_cast<std::uint32_t>(value.asInteger()); break;
        case SettingKind::Signed:
            if (!value.isInteger()) return false;
            values[i] = static_cast<std::int32_t>(value.asInteger()); break;
        case SettingKind::Real:
            if (!value.isReal() || !std::isfinite(value.asReal()) ||
                !std::isfinite(static_cast<float>(value.asReal()))) return false;
            values[i] = static_cast<float>(value.asReal()); break;
        }
    }
    return true;
}

struct ViewerStore {
    std::filesystem::path settingsPath() const {
        const auto bytes = gSavedSettings.getString("ClientSettingsFile");
        return std::filesystem::path(std::u8string(bytes.begin(), bytes.end()));
    }
    std::filesystem::path journalPath() const {
        auto path = settingsPath(); path += ".pfotenblick-smooth.xml"; return path;
    }
    bool persistent() const {
        return LLAppViewer::instance() && !LLAppViewer::instance()->isSecondInstance();
    }
    void flush() { LLPerfStats::tunables.applyUpdates(); }
    SmoothSettings read() const {
        SmoothSettings values;
        for (std::size_t i = 0; i < SmoothSchema.size(); ++i) {
            const auto& spec = SmoothSchema[i];
            switch (spec.kind) {
            case SettingKind::Boolean: values[i] = static_cast<bool>(gSavedSettings.getBOOL(spec.name)); break;
            case SettingKind::Unsigned: values[i] = static_cast<std::uint32_t>(gSavedSettings.getU32(spec.name)); break;
            case SettingKind::Signed: values[i] = static_cast<std::int32_t>(gSavedSettings.getS32(spec.name)); break;
            case SettingKind::Real: values[i] = static_cast<float>(gSavedSettings.getF32(spec.name)); break;
            }
        }
        return values;
    }
    void set(std::size_t i, const SmoothSettings& values) {
        std::visit([&](auto value) {
            using Value = decltype(value);
            const auto* name = SmoothSchema[i].name;
            if constexpr (std::is_same_v<Value, bool>) gSavedSettings.setBOOL(name, value);
            else if constexpr (std::is_same_v<Value, std::uint32_t>) gSavedSettings.setU32(name, value);
            else if constexpr (std::is_same_v<Value, std::int32_t>) gSavedSettings.setS32(name, value);
            else gSavedSettings.setF32(name, value);
        }, values[i]);
    }
    void assign(const SmoothSettings& values) {
        // Stop tuning and discard pending updates BEFORE restoring controls.
        // AutoTuneLock has a callback which also writes AutoTuneFPS.
        gSavedSettings.setBOOL("AutoTuneLock", false);
        gSavedSettings.setBOOL("AutoTuneFPS", false);
        LLPerfStats::tunables.resetChanges();
        for (std::size_t i = 0; i < SmoothSchema.size(); ++i)
            if (i != Tune && i != Continuous) set(i, values);
        set(Continuous, values);
        set(Tune, values);
        // Enabling AutoTuneFPS can change its ART control as a side effect.
        set(AvatarTimeLimit, values);
        auto& tune = LLPerfStats::tunables;
        tune.nonImpostors = gSavedSettings.getU32("RenderAvatarMaxNonImpostors");
        tune.reflectionDetail = gSavedSettings.getS32("RenderReflectionDetail");
        tune.farClip = gSavedSettings.getF32("RenderFarClip");
        tune.userMinDrawDistance = gSavedSettings.getF32("AutoTuneRenderFarClipMin");
        tune.userTargetDrawDistance = gSavedSettings.getF32("AutoTuneRenderFarClipTarget");
        tune.userImpostorDistance = gSavedSettings.getF32("AutoTuneImpostorFarAwayDistance");
        tune.userImpostorDistanceTuningEnabled = gSavedSettings.getBOOL("AutoTuneImpostorByDistEnabled");
        tune.userFPSTuningStrategy = gSavedSettings.getU32("TuningFPSStrategy");
        tune.userTargetFPS = gSavedSettings.getU32("TargetFPS");
        tune.userAutoTuneLock = gSavedSettings.getBOOL("AutoTuneLock");
        tune.userAutoTuneEnabled = gSavedSettings.getBOOL("AutoTuneFPS");
        tune.updateRenderCostLimitFromSettings();
        tune.resetChanges();
        tune.autoTuneTimeout = true;
        LLPerfStats::belowTargetFPS = false;
        LLPerfStats::lastGlobalPrefChange = gFrameCount;
    }
    bool checkpoint(const std::optional<SmoothSettings>& before) {
        // Other instances keep an in-memory backup, without rewriting the
        // first instance's preferences or taking ownership of its journal.
        if (!persistent()) return true;
        if (settingsPath().empty()) return false;
        if (before) {
            std::error_code error;
            if (std::filesystem::exists(journalPath(), error) || error) return false;
            LLSD document;
            document["version"] = 1;
            document["settings_file"] = gSavedSettings.getString("ClientSettingsFile");
            document["before"] = encode(*before);
            return atomicSmoothFile(journalPath(), [&](const auto& temporary) {
                std::ofstream output(temporary, std::ios::binary | std::ios::trunc);
                if (!output) return false;
                LLSDSerialize::toPrettyXML(document, output);
                output.flush(); return output.good();
            }, [&](const auto& temporary) {
                LLSD check;
                SmoothSettings decoded;
                return parseDocument(temporary, check) && decode(check["before"], decoded) && decoded == *before;
            });
        }
        // Atomically save the restored live preferences before deleting the
        // journal. Parsing the staged file also catches truncated writes.
        if (!atomicSmoothFile(settingsPath(), [&](const auto& temporary) {
                const auto encoded = temporary.u8string();
                return gSavedSettings.saveToFile(std::string(encoded.begin(), encoded.end()), true) > 0;
            }, [](const auto& temporary) { LLSD check; return parseDocument(temporary, check); })) return false;
        std::error_code error;
        std::filesystem::remove(journalPath(), error);
        return !error;
    }
};
ViewerStore sStore;
SmoothSession<ViewerStore> sSession(sStore);

void refreshAvatars() {
    for (auto* character : LLCharacter::sInstances) {
        auto* avatar = dynamic_cast<LLVOAvatar*>(character);
        if (avatar && !avatar->isDead()) avatar->updateTooSlow();
    }
}

void warning() {
    LLSD args;
    args["MESSAGE"] = "Pfotenblick konnte die Grafiksicherung nicht abschliessen. "
                      "Vorherige Einstellungen bleiben erhalten; die Anpassung wurde nicht neu gestartet.";
    LLNotificationsUtil::add("SystemMessage", args);
}

void changed() {
    if (sChanging) return;
    sChanging = true;
    const bool wanted = gSavedSettings.getBOOL(Active);
    bool ok = false;
    if (!sBlockedJournal) {
        if (wanted) {
            LLPerfStats::StatsRecorder::setAutotuneInit();
            ok = sSession.enable();
        } else ok = sSession.disable();
    }
    gSavedSettings.setBOOL(Active, sSession.enabled());
    refreshAvatars();
    sChanging = false;
    if (!ok) warning();
}
} // namespace

void recoverSmoothMode() {
    gSavedSettings.setBOOL(Active, false);
    if (sStore.settingsPath().empty()) return;
    std::error_code error;
    const bool exists = std::filesystem::exists(sStore.journalPath(), error);
    if (error) { sBlockedJournal = true; sRecoveryWarning = true; return; }
    if (!exists) return;
    LLSD document;
    SmoothSettings before;
    if (error || !parseDocument(sStore.journalPath(), document) ||
        !document["version"].isInteger() || document["version"].asInteger() != 1 ||
        document["settings_file"].asString() != gSavedSettings.getString("ClientSettingsFile") ||
        !decode(document["before"], before)) {
        sBlockedJournal = true;
        sRecoveryWarning = true;
        return;
    }
    sRecoveryWarning = !sSession.recover(before);
}

void initSmoothMode() {
    sConnection = gSavedSettings.getControl(Active)->getSignal()->connect(
        [](LLControlVariable*, const LLSD&, const LLSD&) { changed(); });
    if (sRecoveryWarning) warning();
    LL_INFOS("Performance") << "Pfotenblick: reversible smooth mode ready" << LL_ENDL;
}

void shutdownSmoothMode() {
    if (!sConnection.connected() && !sSession.hasBackup()) return;
    sConnection.disconnect();
    gSavedSettings.setBOOL(Active, false);
    sSession.disable();
    refreshAvatars();
}
} // namespace pfotenblick
