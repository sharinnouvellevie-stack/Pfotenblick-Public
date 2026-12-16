// SPDX-License-Identifier: LGPL-2.1-or-later
#pragma once
#include <filesystem>
#include <system_error>

namespace pfotenblick {
template<class Writer, class Validator>
bool atomicSmoothFile(const std::filesystem::path& destination,
                      Writer write, Validator validate) {
    auto temporary = destination;
    temporary += ".pfotenblick-smooth-tmp";
    std::error_code error;
    if (write(temporary) && validate(temporary)) {
        // Same-directory rename replaces the file as one filesystem operation.
        std::filesystem::rename(temporary, destination, error);
        if (!error) return true;
    }
    std::filesystem::remove(temporary, error);
    return false;
}
} // namespace pfotenblick
