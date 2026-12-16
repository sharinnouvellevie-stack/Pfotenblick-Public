// SPDX-License-Identifier: LGPL-2.1-or-later
#pragma once
#include <algorithm>
#include <map>
#include <set>
#include <string>
#include <utility>
#include <vector>

namespace pfotenblick {
struct ImageEntry {
    std::string item;
    std::string asset;
    std::string name;
    std::string folder;
    bool link = false;
    bool trash = false;
};
struct DuplicateImage {
    ImageEntry image;
    std::size_t copies = 0;
};

// A shared asset identifies the same SL image. Names and outfit links do not.
// Different uploads of visually identical pictures remain separate assets.
class DuplicateImages {
public:
    void add(ImageEntry image) {
        if (image.link || image.trash || nullId(image.item) || nullId(image.asset)) return;
        if (!mItems.insert(image.item).second) return;
        mAssets[image.asset].push_back(std::move(image));
    }
    std::vector<DuplicateImage> rows() const {
        std::vector<DuplicateImage> result;
        for (const auto& group : mAssets) {
            if (group.second.size() < 2) continue;
            auto entries = group.second;
            std::sort(entries.begin(), entries.end(), [](const auto& a, const auto& b) {
                if (a.name != b.name) return a.name < b.name;
                if (a.folder != b.folder) return a.folder < b.folder;
                return a.item < b.item;
            });
            for (auto& image : entries) result.push_back({std::move(image), entries.size()});
        }
        return result;
    }
    std::size_t groups() const {
        return std::count_if(mAssets.begin(), mAssets.end(), [](const auto& v) { return v.second.size() > 1; });
    }
    void clear() { mAssets.clear(); mItems.clear(); }
private:
    static bool nullId(const std::string& id) {
        return id.empty() || id == "00000000-0000-0000-0000-000000000000";
    }
    std::map<std::string, std::vector<ImageEntry>> mAssets;
    std::set<std::string> mItems;
};
}
