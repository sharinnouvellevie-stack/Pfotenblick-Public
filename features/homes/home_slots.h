// SPDX-License-Identifier: LGPL-2.1-or-later
// Three independently named destinations; independent of viewer UI and files.
#ifndef PFOTENBLICK_HOME_SLOTS_H
#define PFOTENBLICK_HOME_SLOTS_H
#include <array>
#include <cmath>
#include <limits>
#include <string>
#include <utility>

namespace pfotenblick {
constexpr int HomeCount = 3;
struct Home {
    std::string name;
    std::string grid;
    std::string region;
    std::array<double, 3> position{};
    bool valid() const {
        if (grid.empty() || region.empty()) return false;
        // Viewer SLURL formatting rounds coordinates into signed integers.
        for (double value : position)
            if (!std::isfinite(value) || value < 0 || value > std::numeric_limits<int>::max()/2) return false;
        return true;
    }
    bool available(const std::string& current_grid) const {
        return valid() && grid == current_grid;
    }
};
class HomeSlots {
    std::array<Home, HomeCount> slots_{};
public:
    const Home& at(int index) const { return slots_.at(index); }
    bool save(int index, Home home) {
        if (index < 0 || index >= HomeCount || !home.valid()) return false;
        slots_[index] = std::move(home);
        return true;
    }
    bool rename(int index, std::string name) {
        if (index < 0 || index >= HomeCount) return false;
        slots_[index].name = std::move(name);
        return true;
    }
    bool clear(int index) {
        if (index < 0 || index >= HomeCount) return false;
        std::string name = slots_[index].name;
        slots_[index] = Home{};
        slots_[index].name = std::move(name);
        return true;
    }
};
}
#endif
