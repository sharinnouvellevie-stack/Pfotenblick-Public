// Compile and click the exact binding extracted from llnavigationbar.cpp.
#include <functional>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

struct LLSD {};
struct LLUICtrl {};
struct LLButton : LLUICtrl {
    std::function<void(LLUICtrl*, const LLSD&)> callback;
    void setCommitCallback(decltype(callback) action) { callback = std::move(action); }
    void click() { if (callback) callback(this, LLSD{}); }
};
struct View {
    LLButton* button = nullptr;
    template<class T> T* findChild(const std::string& name) {
        return name == "pfotenblick_chatgpt" ? static_cast<T*>(button) : nullptr;
    }
};
struct LLWeb {
    static inline std::vector<std::pair<std::string, std::string>> opened;
    static void loadURLInternal(const std::string& url, const std::string& target) {
        opened.emplace_back(url, target);
    }
};
std::ostringstream log_stream;
#define LL_INFOS(category) log_stream
#define LL_ENDL '\n'
void bindNavigation(View* mView) {
#include "binding_under_test.inc"
}
void require(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}
int main() {
    try {
        // No menu registry exists here. This is the startup condition that
        // left the package-7 XUI button visible but permanently disconnected.
        LLButton button;
        View view{&button};
        bindNavigation(&view);
        require(static_cast<bool>(button.callback), "The button has no native click action");
        require(LLWeb::opened.empty(), "Creating the button must not open the site");
        button.click();
        require(LLWeb::opened.size() == 1, "One click must open one browser");
        require(LLWeb::opened[0].first == "https://chatgpt.com/", "Wrong ChatGPT URL");
        require(LLWeb::opened[0].second == "pfotenblick_chatgpt", "Missing stable browser target");
        button.click();
        require(LLWeb::opened.size() == 2 && LLWeb::opened[1] == LLWeb::opened[0],
                "Further clicks must address the same ChatGPT browser target");
        require(log_stream.str().find("Pfotenblick: native ChatGPT navigation ready") != std::string::npos,
                "Missing native binding marker");
        View otherSkin;
        bindNavigation(&otherSkin);
        require(LLWeb::opened.size() == 2, "A skin without the button must not open a browser");
        std::cout << "Native ChatGPT click test passed without a menu registry.\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
