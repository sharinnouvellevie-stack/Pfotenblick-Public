#include <windows.h>
#include <stdexcept>
#include <iostream>
#include "integrated_cat.h"

using namespace pfotenblick;
namespace {
void check(bool condition, const char* text) { if (!condition) throw std::runtime_error(text); }
LRESULT CALLBACK viewerProc(HWND window, UINT message, WPARAM wp, LPARAM lp) {
    if (handleTitlebarCatMessage(window, message, wp, lp)) return 0;
    return DefWindowProcW(window, message, wp, lp);
}
void pumpFor(DWORD duration) {
    const ULONGLONG end = GetTickCount64() + duration;
    do {
        MSG message{};
        while (PeekMessageW(&message, nullptr, 0, 0, PM_REMOVE)) {
            check(message.message != WM_QUIT, "The cat must not quit the viewer thread");
            TranslateMessage(&message); DispatchMessageW(&message);
        }
        Sleep(10);
    } while (GetTickCount64() < end);
}
HWND createViewer(HINSTANCE module) {
    HWND viewer = CreateWindowExW(WS_EX_APPWINDOW | WS_EX_WINDOWEDGE, L"PfotenblickIntegratedCatTest",
                                  L"Firestorm-Pfotenblick - Built-in cat test", WS_OVERLAPPEDWINDOW | WS_CLIPSIBLINGS | WS_CLIPCHILDREN,
                                  40, 40, 1200, 600, nullptr, nullptr, module, nullptr);
    check(viewer != nullptr, "Viewer window creation failed");
    check(attachTitlebarCat(viewer), "Built-in cat must attach without a launcher or external process");
    ShowWindow(viewer, SW_MAXIMIZE);
    return viewer;
}
}
int WINAPI wWinMain(HINSTANCE module, HINSTANCE, PWSTR, int) {
    // The embedded manifest supplies PerMonitorV2 awareness. Compile this test
    // with Firestorm's legacy SDK target to catch missing modern declarations.
    try {
        WNDCLASSW type{};
        type.hInstance = module; type.lpszClassName = L"PfotenblickIntegratedCatTest";
        type.lpfnWndProc = viewerProc; type.style = CS_OWNDC | CS_HREDRAW | CS_VREDRAW;
        check(RegisterClassW(&type) != 0, "Viewer class creation failed");
        HWND viewer = createViewer(module);
        pumpFor(850);
        auto state = titlebarCatSnapshot(viewer);
        check(state.overlay && IsWindowVisible(state.overlay), "Cat must automatically appear in the maximized viewer caption");
        check(state.elapsed > .3 && state.frame >= 0 && state.visiblePixels > 8, "The viewer's own timer must animate actual cat pixels");
        DWORD pid = 0;
        GetWindowThreadProcessId(state.overlay, &pid);
        check(pid == GetCurrentProcessId(), "Cat must run inside the viewer process");
        check(GetWindow(state.overlay, GW_OWNER) == viewer, "Cat must belong to the viewer window");
        check(SendMessageW(state.overlay, WM_NCHITTEST, 0, 0) == HTTRANSPARENT, "Caption input must pass through the cat");
        check(!handleTitlebarCatMessage(viewer, WM_TIMER, 0, 0), "Existing viewer timers must remain available");
        ShowWindow(viewer, SW_MINIMIZE); pumpFor(350);
        check(!IsWindowVisible(state.overlay), "Cat must hide with a minimized viewer");
        ShowWindow(viewer, SW_RESTORE); pumpFor(450);
        check(IsWindowVisible(state.overlay), "Cat must reappear after restore");
        HWND oldOverlay = state.overlay;
        DestroyWindow(viewer);
        check(!IsWindow(oldOverlay), "Destroying the viewer must clean up its cat");
        viewer = createViewer(module); pumpFor(700);
        state = titlebarCatSnapshot(viewer);
        check(state.overlay && IsWindowVisible(state.overlay) && state.visiblePixels > 8,
              "A recreated viewer must automatically receive a new built-in cat");
        detachTitlebarCat(viewer);
        check(titlebarCatSnapshot(viewer).overlay == nullptr && !IsWindow(state.overlay), "Explicit shutdown must release all cat windows");
        DestroyWindow(viewer);
        std::cout << "Passed built-in cat: automatic startup, own process and timer, visible pixels, maximization, input, restore and window recreation\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
