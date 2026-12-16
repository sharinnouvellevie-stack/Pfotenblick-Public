// SPDX-License-Identifier: LGPL-2.1-or-later
#pragma once
#include <cstdint>
#include <string>
#include <string_view>

namespace pfotenblick {
inline constexpr char ChatGPTURL[] = "https://chatgpt.com/";
inline constexpr char ChatGPTTarget[] = "pfotenblick_chatgpt";
inline constexpr char ChatGPTProfileDirectory[] = "pfotenblick_chatgpt_profile";
inline constexpr char ChatGPTClearProfile[] = "PfotenblickChatGPTClearProfile";

inline bool isChatGPTTarget(std::string_view target) {
    return target == ChatGPTTarget;
}
inline bool isChatGPTOpen(std::string_view url, std::string_view target) {
    return url == ChatGPTURL && (target.empty() || isChatGPTTarget(target));
}
inline bool rememberChatGPT(std::string_view target, std::string_view plugin,
                           bool clean_browser, bool second_viewer) {
    return isChatGPTTarget(target) && plugin == "media_plugin_cef" &&
           !clean_browser && !second_viewer;
}
inline std::string browserProfilePath(const std::string& base, bool remember,
                                     const std::string& separator, std::uint64_t process_id) {
    // A remembered profile already has a dedicated absolute path outside
    // cef_cache. Other browsers retain the upstream per-process isolation.
    if (remember) return base;
    return base + "cef_cache" + separator + std::to_string(process_id);
}
} // namespace pfotenblick
