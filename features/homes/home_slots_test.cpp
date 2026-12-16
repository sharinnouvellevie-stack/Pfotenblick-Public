// SPDX-License-Identifier: LGPL-2.1-or-later
#include "home_slots.h"
#include <iostream>
#include <limits>
#include <stdexcept>
void require(bool ok, const char* message) { if (!ok) throw std::runtime_error(message); }
int main() {
    using namespace pfotenblick;
    HomeSlots slots;
    for (int i=0;i<HomeCount;++i) require(!slots.at(i).available("agni"), "Empty slot can teleport");
    Home home{"Mein Zuhause", "agni", "Test Region", {128,128,1500.25}};
    require(slots.save(0,home), "Skybox destination not saved");
    home.name="Mia"; home.region="Another Region"; home.position={64,64,25};
    require(slots.save(1,home), "Second destination not saved");
    home.name="Nora"; home.position={0,0,0};
    require(slots.save(2,home), "Third destination at origin not saved");
    require(slots.at(0).position[2]==1500.25 && slots.at(0).region=="Test Region", "Other save changed first destination or skybox height");
    require(!slots.at(0).available("aditi"), "Destination can cross grids");
    require(slots.rename(0,"Zu Hause bei den Kätzchen"), "Unicode name rejected");
    require(slots.at(0).position[2]==1500.25, "Rename changed destination");
    require(slots.clear(1) && !slots.at(1).valid(), "Clear left a teleport target");
    require(slots.at(1).name=="Mia" && slots.at(2).name=="Nora", "Clear changed names or other slot");
    for (double bad : {-1.0, std::numeric_limits<double>::max(),std::numeric_limits<double>::infinity(),std::numeric_limits<double>::quiet_NaN()}) {
        home.position[2]=bad;
        require(!slots.save(0,home) && slots.at(0).position[2]==1500.25, "Invalid coordinates replaced saved home");
    }
    home.position={1024,2048,4000}; home.grid="opensim";
    require(slots.save(1,home), "Varregion position rejected");
    home.region.clear();
    require(!slots.save(2,home) && slots.at(2).name=="Nora", "Missing region replaced a saved home");
    require(!slots.save(3,home) && !slots.clear(-1) && !slots.rename(99,"bad"), "Out-of-range write accepted");
    std::cout<<"Three-home tests passed: independent targets, skybox height, names, deletion, grid isolation, invalid coordinates and varregions.\n";
}
