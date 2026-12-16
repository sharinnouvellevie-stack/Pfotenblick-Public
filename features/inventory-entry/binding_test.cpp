#include <functional>
#include <stdexcept>
#include <string>
#include <iostream>
#include <utility>

struct LLSD {
    std::string value;
    explicit LLSD(std::string v = {}) : value(std::move(v)) {}
    const std::string& asString() const { return value; }
};
struct LLUICtrl { virtual ~LLUICtrl() = default; };
struct ControlGroup {
    int visibility = 0;
    std::string requested;
    int* getControl(const std::string& name) { requested = name; return &visibility; }
};
struct LLFloater {
    static ControlGroup* getControlGroup() { static ControlGroup group; return &group; }
};
struct LLFloaterReg {
    static inline std::string declared, opened;
    static inline bool visible = false;
    static std::string declareVisibilityControl(const std::string& name) { declared = name; return name + "_visible"; }
    static void toggleInstance(const std::string& name, const LLSD&) { opened = name; visible = !visible; }
};
struct LLButton : LLUICtrl {
    int* control = nullptr;
    std::function<void(LLUICtrl*, const LLSD&)> click;
    void setControlVariable(int* value) { control = value; }
    void setClickedCallback(std::function<void(LLUICtrl*, const LLSD&)> callback) { click = std::move(callback); }
    static void setFloaterToggle(LLUICtrl*, const LLSD&);
};
#include "actual_binding.inc"
#include "target.inc"

void require(bool value) { if (!value) throw std::runtime_error("Inventory wardrobe click did not reach its native floater"); }
int main() {
    LLButton button;
    LLButton::setFloaterToggle(&button, LLSD(TargetFloater));
    require(LLFloaterReg::declared == TargetFloater && button.control && bool(button.click));
    require(!LLFloaterReg::visible && LLFloaterReg::opened.empty());
    button.click(&button, LLSD());
    require(LLFloaterReg::opened == TargetFloater && LLFloaterReg::visible);
    button.click(&button, LLSD());
    require(!LLFloaterReg::visible);
    std::cout << "Exact native inventory button binding opens and toggles the registered wardrobe.\n";
}
