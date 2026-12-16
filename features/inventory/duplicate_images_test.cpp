// SPDX-License-Identifier: LGPL-2.1-or-later
#include "duplicate_images.h"
#include <iostream>
#include <stdexcept>

void require(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}
int main() {
    using pfotenblick::DuplicateImages;
    DuplicateImages images;
    images.add({"item-a", "asset-a", "Same name", "Clothes"});
    images.add({"item-b", "asset-b", "Same name", "Textures"});
    require(images.rows().empty(), "equal names must not identify equal images");
    images.add({"item-c", "asset-a", "Another name", "Pictures"});
    images.add({"outfit-link", "asset-a", "Outfit photo", "Outfits", true});
    images.add({"trash-item", "asset-a", "Deleted", "Trash", false, true});
    images.add({"item-a", "asset-a", "Same name", "Clothes"});
    images.add({"unknown-a", "", "No asset", "Textures"});
    images.add({"unknown-b", "00000000-0000-0000-0000-000000000000", "Hidden", "Textures"});
    require(images.groups() == 1, "one shared-image group");
    const auto rows = images.rows();
    require(rows.size() == 2 && rows[0].copies == 2 && rows[1].copies == 2, "links/trash/repeated items must be excluded");
    require(rows[0].image.item == "item-c" && rows[1].image.item == "item-a", "stable ordering and original item IDs");
    images.clear();
    require(images.groups() == 0 && images.rows().empty(), "new scans must not retain old results");
    for (int i = 0; i < 50000; ++i)
        images.add({"item-"+std::to_string(i), "asset-"+std::to_string(i/2), "Image", "Folder"});
    require(images.groups() == 25000 && images.rows().size() == 50000, "large inventories must retain every duplicate");
    std::cout << "Duplicate-image identity, exclusions, stable results and 50,000-item scan passed.\n";
}
