#include <functional>
#include <iostream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

using S32 = int;
struct LLSD {
    std::string value;
    LLSD(std::string v = {}) : value(std::move(v)) {}
    const std::string& asString() const { return value; }
};
struct LLUICtrl { virtual ~LLUICtrl() = default; };
struct LLPanel {
    std::string name;
    const std::string& getName() const { return name; }
};
struct LLTabTuple { LLPanel* mTabPanel; };
std::vector<std::function<void()>> Idle;
void doOnIdleOneTime(std::function<void()> action) { Idle.push_back(std::move(action)); }
void idle() { auto queue = std::move(Idle); Idle.clear(); for (auto& action : queue) action(); }
struct LLFloaterReg {
    static inline std::string opened;
    static inline int opens = 0;
    static void showInstance(const std::string& name) { opened = name; ++opens; }
};
struct LLTabContainer : LLUICtrl {
    std::vector<LLPanel> panels{{"All Items"}, {"Recent Items"}, {"Worn Items"}, {"pfotenblick_wardrobe_tab"}, {"Custom filter"}};
    std::vector<LLTabTuple> tuples;
    std::function<bool(LLUICtrl*, const LLSD&)> validate;
    std::function<void(LLUICtrl*, const LLSD&)> commit;
    decltype(validate)* mValidateSignal = nullptr;
    decltype(commit)* mCommitSignal = nullptr;
    int active = 0, commits = 0, selections = 0;
    LLTabContainer() {
        for (auto& panel : panels) tuples.push_back({&panel});
        commit = [this](LLUICtrl*, const LLSD&) { ++commits; };
        mCommitSignal = &commit;
    }
    void setValidateCallback(decltype(validate) callback) { validate = std::move(callback); mValidateSignal = &validate; }
    S32 getTabCount() const { return static_cast<S32>(tuples.size()); }
    LLTabTuple* getTab(S32 index) { return &tuples.at(index); }
    bool setTab(S32 index) { active = index; ++selections; return true; }
    bool selectTab(S32 which);
};
#include "native_tab_binding.inc"

void require(bool value) { if (!value) throw std::runtime_error("Inventory action tab changed native selection or failed to open the wardrobe safely"); }
int main() {
    LLTabContainer tabs;
    bindNativeInventoryTab(&tabs);
    require(!tabs.selectTab(3));
    require(tabs.active == 0 && tabs.commits == 0 && tabs.selections == 0);
    require(LLFloaterReg::opens == 0 && Idle.size() == 1);
    idle();
    require(LLFloaterReg::opens == 1 && LLFloaterReg::opened == "pfotenblick_inventory");
    require(tabs.selectTab(2) && tabs.active == 2 && tabs.commits == 1);
    require(!tabs.selectTab(3) && tabs.active == 2 && tabs.commits == 1 && tabs.selections == 1);
    require(LLFloaterReg::opens == 1 && Idle.size() == 1);
    idle();
    require(LLFloaterReg::opens == 2);
    require(tabs.selectTab(4) && tabs.active == 4 && tabs.commits == 2 && Idle.empty());
    require(!tabs.selectTab(-1) && !tabs.selectTab(99) && Idle.empty());
    std::cout << "Actual native tab validation preserves the current inventory panel, opens the wardrobe once after the event, and keeps native/custom tabs working.\n";
}
