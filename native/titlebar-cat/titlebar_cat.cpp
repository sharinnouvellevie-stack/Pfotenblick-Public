// A click-through, non-activating cat in Pfotenblick's native Windows caption.
// No global hooks, injection, viewer modification, network access or login data.
#include <windows.h>
#include <dwmapi.h>
#include <objidl.h>
#include <gdiplus.h>
#include <shellapi.h>

#include <algorithm>
#include <chrono>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

#include "animation.h"

namespace fs = std::filesystem;
using namespace pfotenblick;

namespace {
constexpr wchar_t kOverlayClass[] = L"PfotenblickTitlebarCatOverlay";
constexpr wchar_t kControllerClass[] = L"PfotenblickTitlebarCatController";
constexpr UINT_PTR kTimer = 1;
HINSTANCE instance;
bool selfTesting = false;
constexpr wchar_t kTestViewerClass[] = L"PfotenblickCatViewerTest";
constexpr UINT kRecreateTestViewer = WM_APP + 20;

struct Handle {
    HANDLE value = nullptr;
    ~Handle() { if (value && value != INVALID_HANDLE_VALUE) CloseHandle(value); }
    Handle() = default;
    Handle(const Handle&) = delete;
    Handle& operator=(const Handle&) = delete;
};

void require(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

fs::path executableDirectory() {
    std::vector<wchar_t> buffer(32768);
    const DWORD length = GetModuleFileNameW(nullptr, buffer.data(), static_cast<DWORD>(buffer.size()));
    require(length > 0 && length < buffer.size(), "Programmpfad konnte nicht gelesen werden.");
    return fs::path(std::wstring(buffer.data(), length)).parent_path();
}

bool samePath(const fs::path& left, const fs::path& right) {
    return _wcsicmp(left.lexically_normal().c_str(), right.lexically_normal().c_str()) == 0;
}

bool isViewer(const fs::path& path) {
    const auto name = path.filename().wstring();
    const DWORD attributes = GetFileAttributesW(path.c_str());
    return (_wcsicmp(name.c_str(), L"Firestorm-Pfotenblick.exe") == 0 ||
            _wcsicmp(name.c_str(), L"FirestormOS-Pfotenblick.exe") == 0) &&
           attributes != INVALID_FILE_ATTRIBUTES && !(attributes & FILE_ATTRIBUTE_DIRECTORY);
}

fs::path viewerIn(const fs::path& directory) {
    for (const auto* name : {L"Firestorm-Pfotenblick.exe", L"FirestormOS-Pfotenblick.exe"}) {
        const auto path = directory / name;
        if (isViewer(path)) return path;
    }
    return {};
}

fs::path findViewer() {
    auto path = viewerIn(executableDirectory());
    if (!path.empty()) return path;
    for (const HKEY hive : {HKEY_CURRENT_USER, HKEY_LOCAL_MACHINE}) {
        for (const REGSAM view : {KEY_WOW64_64KEY, KEY_WOW64_32KEY}) {
            for (const auto* name : {L"Firestorm-Pfotenblick", L"FirestormOS-Pfotenblick"}) {
                const std::wstring key = std::wstring(L"SOFTWARE\\The Phoenix Firestorm Project\\") + name;
                wchar_t value[32768]{};
                DWORD bytes = sizeof(value);
                if (RegGetValueW(hive, key.c_str(), nullptr, RRF_RT_REG_SZ | (view == KEY_WOW64_64KEY ? RRF_SUBKEY_WOW6464KEY : RRF_SUBKEY_WOW6432KEY), nullptr, value, &bytes) == ERROR_SUCCESS) {
                    path = viewerIn(value);
                    if (!path.empty()) return path;
                }
            }
        }
    }
    return {};
}

struct WindowSearch {
    fs::path path;
    HWND result = nullptr;
    long long largest = 0;
};

BOOL CALLBACK searchWindow(HWND window, LPARAM parameter) {
    auto& search = *reinterpret_cast<WindowSearch*>(parameter);
    if (!IsWindowVisible(window) || GetWindow(window, GW_OWNER) ||
        (GetWindowLongPtrW(window, GWL_STYLE) & WS_CAPTION) != WS_CAPTION) return TRUE;
    DWORD pid = 0;
    GetWindowThreadProcessId(window, &pid);
    Handle process;
    process.value = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pid);
    if (!process.value) return TRUE;
    wchar_t name[32768]{};
    DWORD count = 32768;
    if (!QueryFullProcessImageNameW(process.value, 0, name, &count) || !samePath(name, search.path)) return TRUE;
    RECT rect{};
    if (!GetWindowRect(window, &rect)) return TRUE;
    const long long area = static_cast<long long>(rect.right - rect.left) * (rect.bottom - rect.top);
    if (area > search.largest) { search.result = window; search.largest = area; }
    return TRUE;
}

HWND viewerWindow(const fs::path& path) {
    WindowSearch search{path};
    EnumWindows(searchWindow, reinterpret_cast<LPARAM>(&search));
    return search.result;
}

Layout captionLayout(HWND viewer, bool useFallback = false) {
    if (!IsWindowVisible(viewer) || IsIconic(viewer) ||
        (GetWindowLongPtrW(viewer, GWL_STYLE) & WS_CAPTION) != WS_CAPTION) return {};
    DWORD cloaked = 0;
    if (SUCCEEDED(DwmGetWindowAttribute(viewer, DWMWA_CLOAKED, &cloaked, sizeof(cloaked))) && cloaked) return {};
    TITLEBARINFO info{};
    info.cbSize = sizeof(info);
    const bool titleInfo = !useFallback && GetTitleBarInfo(viewer, &info) &&
                           !(info.rgstate[0] & (STATE_SYSTEM_INVISIBLE | STATE_SYSTEM_OFFSCREEN)) &&
                           info.rcTitleBar.bottom - info.rcTitleBar.top >= 14;
    RECT window{};
    if (!GetWindowRect(viewer, &window)) return {};
    UINT dpi = GetDpiForWindow(viewer);
    if (!dpi) dpi = 96;
    const auto scaled = [dpi](int value) { return MulDiv(value, static_cast<int>(dpi), 96); };
    if (!titleInfo) {
        WINDOWINFO windowInfo{};
        windowInfo.cbSize = sizeof(windowInfo);
        if (!GetWindowInfo(viewer, &windowInfo)) return {};
        const int border = static_cast<int>(windowInfo.cxWindowBorders);
        info.rcTitleBar = {window.left + border + GetSystemMetricsForDpi(SM_CXSMICON, dpi),
                          windowInfo.rcClient.top - GetSystemMetricsForDpi(SM_CYCAPTION, dpi),
                          window.right - border, windowInfo.rcClient.top};
    }
    if (IsZoomed(viewer)) {
        MONITORINFO monitor{};
        monitor.cbSize = sizeof(monitor);
        if (GetMonitorInfoW(MonitorFromWindow(viewer, MONITOR_DEFAULTTONEAREST), &monitor))
            info.rcTitleBar.top = std::max(info.rcTitleBar.top, monitor.rcWork.top);
    }
    RECT buttons{};
    int buttonsLeft = info.rcTitleBar.right - 3 * GetSystemMetricsForDpi(SM_CXSIZE, dpi);
    if (SUCCEEDED(DwmGetWindowAttribute(viewer, DWMWA_CAPTION_BUTTON_BOUNDS, &buttons, sizeof(buttons))) && buttons.right > buttons.left)
        buttonsLeft = window.left + buttons.left;

    NONCLIENTMETRICSW metrics{};
    metrics.cbSize = sizeof(metrics);
    HFONT font = nullptr;
    if (SystemParametersInfoForDpi(SPI_GETNONCLIENTMETRICS, sizeof(metrics), &metrics, 0, dpi)) font = CreateFontIndirectW(&metrics.lfCaptionFont);
    wchar_t title[1024]{};
    const int length = GetWindowTextW(viewer, title, 1024);
    // Do not borrow Firestorm's CS_OWNDC/OpenGL device context for font work.
    HDC dc = GetDC(nullptr);
    if (!dc) { if (font) DeleteObject(font); return {}; }
    const HGDIOBJ oldFont = font ? SelectObject(dc, font) : nullptr;
    SIZE text{};
    GetTextExtentPoint32W(dc, title, length, &text);
    if (oldFont) SelectObject(dc, oldFont);
    ReleaseDC(nullptr, dc);
    if (font) DeleteObject(font);
    const int labelRight = info.rcTitleBar.left + text.cx + scaled(8);
    return layoutFor({info.rcTitleBar.left, info.rcTitleBar.top, info.rcTitleBar.right,
                      info.rcTitleBar.bottom, labelRight, buttonsLeft});
}

LRESULT CALLBACK overlayProc(HWND window, UINT message, WPARAM wparam, LPARAM lparam) {
    if (message == WM_NCHITTEST) return HTTRANSPARENT;
    if (message == WM_MOUSEACTIVATE) return MA_NOACTIVATE;
    return DefWindowProcW(window, message, wparam, lparam);
}

HWND createOverlay(HWND owner) {
    HWND window = CreateWindowExW(WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW,
                                  kOverlayClass, L"", WS_POPUP, 0, 0, 1, 1, owner, nullptr, instance, nullptr);
    require(window != nullptr, "Das Katzenfenster konnte nicht erstellt werden.");
    return window;
}

class Renderer {
    IStream* stream_ = nullptr;
    std::unique_ptr<Gdiplus::Bitmap> atlas_;
    HDC dc_ = nullptr;
    HBITMAP dib_ = nullptr;
    HGDIOBJ previous_ = nullptr;
    void* pixels_ = nullptr;
    int width_ = 0, height_ = 0, frame_ = -1;

    void releaseSurface() {
        if (dc_ && previous_) SelectObject(dc_, previous_);
        if (dib_) DeleteObject(dib_);
        if (dc_) DeleteDC(dc_);
        dc_ = nullptr; dib_ = nullptr; previous_ = nullptr; pixels_ = nullptr;
        width_ = height_ = 0; frame_ = -1;
    }

public:
    Renderer() {
        const HRSRC resource = FindResourceW(instance, MAKEINTRESOURCEW(100), RT_RCDATA);
        require(resource != nullptr, "Die Katzengrafik fehlt.");
        const DWORD bytes = SizeofResource(instance, resource);
        const HGLOBAL loaded = LoadResource(instance, resource);
        require(loaded != nullptr && bytes > 0, "Die Katzengrafik konnte nicht geladen werden.");
        const void* data = LockResource(loaded);
        require(data != nullptr, "Die Katzengrafik konnte nicht gelesen werden.");
        const HGLOBAL memory = GlobalAlloc(GMEM_MOVEABLE, bytes);
        require(memory != nullptr, "Zu wenig Speicher fuer die Katzengrafik.");
        void* target = GlobalLock(memory);
        if (!target) { GlobalFree(memory); throw std::runtime_error("Bildspeicher konnte nicht reserviert werden."); }
        std::memcpy(target, data, bytes);
        GlobalUnlock(memory);
        if (FAILED(CreateStreamOnHGlobal(memory, TRUE, &stream_))) { GlobalFree(memory); throw std::runtime_error("Bildspeicher konnte nicht geoeffnet werden."); }
        atlas_.reset(Gdiplus::Bitmap::FromStream(stream_));
        if (!atlas_ || atlas_->GetLastStatus() != Gdiplus::Ok || atlas_->GetWidth() != kColumns * kFrameWidth ||
            atlas_->GetHeight() != ((kFrames + kColumns - 1) / kColumns) * kFrameHeight) {
            atlas_.reset(); stream_->Release(); stream_ = nullptr;
            throw std::runtime_error("Das Format der Katzengrafik stimmt nicht.");
        }
    }

    ~Renderer() {
        releaseSurface();
        atlas_.reset();
        if (stream_) stream_->Release();
    }

    void present(HWND overlay, const Layout& layout, const Pose& pose) {
        if (!dc_ || width_ != layout.width || height_ != layout.height) {
            releaseSurface();
            width_ = layout.width; height_ = layout.height;
            BITMAPINFO info{};
            info.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
            info.bmiHeader.biWidth = width_;
            info.bmiHeader.biHeight = -height_;
            info.bmiHeader.biPlanes = 1;
            info.bmiHeader.biBitCount = 32;
            info.bmiHeader.biCompression = BI_RGB;
            dc_ = CreateCompatibleDC(nullptr);
            dib_ = CreateDIBSection(dc_, &info, DIB_RGB_COLORS, &pixels_, nullptr, 0);
            require(dc_ && dib_ && pixels_, "Die Zeichenflaeche konnte nicht erstellt werden.");
            previous_ = SelectObject(dc_, dib_);
        }
        if (frame_ != pose.frame) {
            std::memset(pixels_, 0, static_cast<size_t>(width_) * height_ * 4);
            Gdiplus::Bitmap bitmap(width_, height_, width_ * 4, PixelFormat32bppPARGB, static_cast<BYTE*>(pixels_));
            Gdiplus::Graphics graphics(&bitmap);
            graphics.SetCompositingMode(Gdiplus::CompositingModeSourceCopy);
            graphics.SetInterpolationMode(Gdiplus::InterpolationModeHighQualityBicubic);
            graphics.SetPixelOffsetMode(Gdiplus::PixelOffsetModeHalf);
            const int sx = pose.frame % kColumns * kFrameWidth;
            const int sy = pose.frame / kColumns * kFrameHeight;
            require(graphics.DrawImage(atlas_.get(), Gdiplus::Rect(0, 0, width_, height_),
                                       sx, sy, kFrameWidth, kFrameHeight, Gdiplus::UnitPixel) == Gdiplus::Ok,
                    "Die Katze konnte nicht gezeichnet werden.");
            graphics.Flush(Gdiplus::FlushIntentionSync);
            frame_ = pose.frame;
        }
        POINT destination{xFor(pose, layout), layout.top}, source{};
        SIZE size{width_, height_};
        BLENDFUNCTION blend{AC_SRC_OVER, 0, static_cast<BYTE>(std::lround(pose.opacity * 255)), AC_SRC_ALPHA};
        require(UpdateLayeredWindow(overlay, nullptr, &destination, &size, dc_, &source, 0, &blend, ULW_ALPHA) != FALSE,
                "Windows konnte die Katze nicht anzeigen.");
    }

    size_t visiblePixels() const {
        const auto* bytes = static_cast<const BYTE*>(pixels_);
        size_t visible = 0;
        if (bytes) for (size_t n = 0; n < static_cast<size_t>(width_) * height_; ++n)
            if (bytes[n * 4 + 3] > 32) ++visible;
        return visible;
    }
};

struct App {
    fs::path path;
    HWND viewer = nullptr, overlay = nullptr;
    Handle process, mutex;
    Renderer renderer;
    ULONGLONG started = GetTickCount64(), previous = started, waitingSince = started;
    DWORD attachedPid = 0;
    bool attachedBefore = false;
    fs::path logPath;
    std::string lastStatus;
    double elapsed = 0;
    UINT interval = 250;
    int lastFrame = -1, lastX = 0, lastY = 0, lastHeight = 0;
    BYTE lastAlpha = 0;

    void status(const std::string& text) {
        if (text == lastStatus) return;
        lastStatus = text;
        if (logPath.empty()) return;
        try { std::ofstream(logPath, std::ios::app) << GetTickCount64() - started << " ms: " << text << '\n'; }
        catch (...) { /* A diagnostic file must never prevent the cat from running. */ }
    }

    void enableLog() {
        wchar_t directory[32768]{};
        const DWORD length = GetEnvironmentVariableW(L"LOCALAPPDATA", directory, 32768);
        if (length == 0 || length >= 32768) return;
        std::error_code error;
        const auto folder = fs::path(directory) / L"Pfotenblick";
        fs::create_directories(folder, error);
        if (error) return;
        logPath = folder / L"Katze-Status.txt";
        std::ofstream(logPath) << "Pfotenblick Katze 1.0.1\n";
    }

    void start() {
        viewer = viewerWindow(path);
        if (viewer) {
            if (IsIconic(viewer)) ShowWindowAsync(viewer, SW_RESTORE);
            SetForegroundWindow(viewer);
            return;
        }
        std::wstring command = L"\"" + path.wstring() + L"\"";
        STARTUPINFOW startup{}; startup.cb = sizeof(startup);
        PROCESS_INFORMATION info{};
        require(CreateProcessW(path.c_str(), command.data(), nullptr, nullptr, FALSE, 0, nullptr,
                                path.parent_path().c_str(), &startup, &info) != FALSE,
                "Pfotenblick konnte nicht gestartet werden.");
        process.value = info.hProcess;
        CloseHandle(info.hThread);
    }

    void tick(HWND controller) {
        const ULONGLONG now = GetTickCount64();
        const double delta = std::min(.25, (now - previous) / 1000.0);
        previous = now;
        // Firestorm can recreate its native window while starting or changing
        // its graphics context. Keep watching the process and attach again.
        if (overlay && (!IsWindow(viewer) || !IsWindow(overlay))) {
            if (IsWindow(overlay)) DestroyWindow(overlay);
            overlay = nullptr; viewer = nullptr;
            waitingSince = now; lastFrame = -1;
            status("Viewer-Fenster wird neu verbunden.");
        }
        if (!overlay) {
            viewer = viewerWindow(path);
            if (!viewer) {
                status("Warte auf das sichtbare Pfotenblick-Fenster.");
                if (attachedBefore && process.value && WaitForSingleObject(process.value, 0) == WAIT_OBJECT_0 && now - waitingSince > 2000) {
                    status("Viewer wurde beendet."); PostQuitMessage(0); return;
                }
                if ((!attachedBefore && now - started > 90000) || (attachedBefore && now - waitingSince > 30000))
                    throw std::runtime_error("Das Pfotenblick-Fenster wurde nicht gefunden. Bitte starte den Viewer einmal ohne Katze und versuche es danach erneut.");
                return;
            }
            DWORD pid = 0; GetWindowThreadProcessId(viewer, &pid);
            if (pid != attachedPid || !mutex.value) {
                if (mutex.value) { CloseHandle(mutex.value); mutex.value = nullptr; }
                const std::wstring name = L"Local\\PfotenblickTitlebarCat-" + std::to_wstring(pid);
                mutex.value = CreateMutexW(nullptr, FALSE, name.c_str());
                require(mutex.value != nullptr, "Die Katze konnte nicht gestartet werden.");
                if (GetLastError() == ERROR_ALREADY_EXISTS) { PostQuitMessage(0); return; }
                if (process.value) CloseHandle(process.value);
                process.value = OpenProcess(SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pid);
                attachedPid = pid;
            }
            overlay = createOverlay(viewer);
            attachedBefore = true;
            status("Sichtbares Viewer-Fenster verbunden.");
        }
        const auto layout = captionLayout(viewer);
        // The owned popup shares the viewer's normal z-order. Do not hide it
        // merely because chat, a floating viewer window or another app has focus.
        const bool visible = layout.visible;
        if (visible) elapsed += delta;
        const auto pose = poseAt(elapsed);
        const bool show = visible && pose.phase != Phase::Hidden;
        if (show) {
            const int x = xFor(pose, layout);
            const BYTE alpha = static_cast<BYTE>(std::lround(pose.opacity * 255));
            if (lastFrame != pose.frame || lastX != x || lastY != layout.top || lastHeight != layout.height || lastAlpha != alpha || !IsWindowVisible(overlay)) {
                renderer.present(overlay, layout, pose);
                lastFrame = pose.frame; lastX = x; lastY = layout.top; lastHeight = layout.height; lastAlpha = alpha;
            }
            if (!IsWindowVisible(overlay)) {
                const HWND predecessor = GetWindow(viewer, GW_HWNDPREV);
                UINT flags = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_NOOWNERZORDER | SWP_SHOWWINDOW;
                if (predecessor == overlay) flags |= SWP_NOZORDER;
                require(SetWindowPos(overlay, predecessor ? predecessor : HWND_TOP, 0, 0, 0, 0, flags) != FALSE,
                        "Die Katze konnte nicht am Viewer eingeblendet werden.");
            }
            status("Katze in der Viewer-Titelleiste sichtbar.");
        } else {
            ShowWindow(overlay, SW_HIDE);
            status(visible ? "Kurze Pause zwischen zwei Runden." : "Viewer erkannt; Titelleiste momentan nicht sichtbar oder zu schmal.");
        }
        const UINT wanted = visible && pose.phase != Phase::Rest ? 62 : 250;
        if (wanted != interval) { interval = wanted; SetTimer(controller, kTimer, interval, nullptr); }
    }

    ~App() { if (overlay && IsWindow(overlay)) DestroyWindow(overlay); }
};

LRESULT CALLBACK controllerProc(HWND window, UINT message, WPARAM wparam, LPARAM lparam) {
    if (message == WM_NCCREATE) {
        const auto* create = reinterpret_cast<CREATESTRUCTW*>(lparam);
        SetWindowLongPtrW(window, GWLP_USERDATA, reinterpret_cast<LONG_PTR>(create->lpCreateParams));
    }
    if (message == WM_TIMER && wparam == kTimer) {
        auto* app = reinterpret_cast<App*>(GetWindowLongPtrW(window, GWLP_USERDATA));
        if (app) {
            try { app->tick(window); }
            catch (const std::exception& error) {
                if (selfTesting) std::cerr << error.what() << '\n';
                else MessageBoxA(nullptr, error.what(), "Pfotenblick Katze", MB_ICONERROR);
                PostQuitMessage(1);
            }
        }
        return 0;
    }
    return DefWindowProcW(window, message, wparam, lparam);
}

void registerClasses() {
    WNDCLASSW overlay{};
    overlay.lpfnWndProc = overlayProc; overlay.hInstance = instance; overlay.lpszClassName = kOverlayClass;
    require(RegisterClassW(&overlay) != 0, "Die Katzenklasse konnte nicht registriert werden.");
    WNDCLASSW controller{};
    controller.lpfnWndProc = controllerProc; controller.hInstance = instance; controller.lpszClassName = kControllerClass;
    require(RegisterClassW(&controller) != 0, "Die Fensterklasse konnte nicht registriert werden.");
}

void selfTest() {
    HWND viewer = CreateWindowExW(0, L"STATIC", L"Firestorm-Pfotenblick - Katzentest", WS_OVERLAPPEDWINDOW,
                                  100, 100, 1200, 500, nullptr, nullptr, instance, nullptr);
    require(viewer != nullptr, "Test viewer window failed");
    ShowWindow(viewer, SW_SHOWNOACTIVATE);
    HWND overlay = createOverlay(viewer);
    const LONG_PTR styles = GetWindowLongPtrW(overlay, GWL_EXSTYLE);
    require((styles & (WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW)) ==
            (WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW), "Overlay must be transparent to input and never activate");
    require(GetWindow(overlay, GW_OWNER) == viewer, "Overlay must belong to the viewer");
    require(SendMessageW(overlay, WM_NCHITTEST, 0, 0) == HTTRANSPARENT, "Caption drag must pass through");
    require(SendMessageW(overlay, WM_MOUSEACTIVATE, 0, 0) == MA_NOACTIVATE, "Cat must never steal focus");
    const auto layout = captionLayout(viewer);
    require(layout.visible, "Native caption must provide room for the cat");
    Renderer renderer;
    for (int frame = 0; frame < kFrames; ++frame) {
        renderer.present(overlay, layout, {Phase::Rest, frame, 1, 1});
        require(renderer.visiblePixels() > 8, "Rendered cat must contain actual visible alpha pixels");
    }
    ShowWindow(overlay, SW_SHOWNOACTIVATE);
    RECT position{}; GetWindowRect(overlay, &position);
    require(position.left == layout.middle && position.top == layout.top, "Cat must sit inside the native caption");
    SetWindowPos(viewer, nullptr, 200, 180, 1200, 500, SWP_NOZORDER | SWP_NOACTIVATE);
    const auto moved = captionLayout(viewer);
    require(moved.visible && moved.top == layout.top + 80 && moved.middle == layout.middle + 100, "Cat must follow moved windows");
    require(captionLayout(viewer, true).visible, "Caption geometry fallback must work without accessibility data");
    ShowWindow(viewer, SW_MAXIMIZE);
    const auto maximized = captionLayout(viewer);
    require(maximized.visible && captionLayout(viewer, true).visible, "Cat must fit a maximized caption and its geometry fallback");
    MONITORINFO monitor{}; monitor.cbSize = sizeof(monitor);
    GetMonitorInfoW(MonitorFromWindow(viewer, MONITOR_DEFAULTTONEAREST), &monitor);
    require(maximized.top >= monitor.rcWork.top, "Maximized cat must not be above the screen");
    ShowWindow(viewer, SW_MINIMIZE);
    require(!captionLayout(viewer).visible, "Cat must hide with a minimized viewer");
    ShowWindow(viewer, SW_RESTORE);
    SetWindowLongPtrW(viewer, GWL_STYLE, WS_POPUP | WS_VISIBLE);
    require(!captionLayout(viewer).visible, "Cat must hide in fullscreen");
    DestroyWindow(overlay);
    DestroyWindow(viewer);
}

bool replacingTestViewer = false;

HWND createTestViewer() {
    return CreateWindowExW(WS_EX_APPWINDOW | WS_EX_WINDOWEDGE, kTestViewerClass,
                          L"Firestorm-Pfotenblick 7.3.0.82941 - Viewer-Test", WS_OVERLAPPEDWINDOW | WS_CLIPSIBLINGS | WS_CLIPCHILDREN,
                          40, 40, 1200, 700, nullptr, nullptr, instance, nullptr);
}

LRESULT CALLBACK testViewerProc(HWND window, UINT message, WPARAM wparam, LPARAM lparam) {
    if (message == kRecreateTestViewer) {
        replacingTestViewer = true;
        const HWND replacement = createTestViewer();
        if (replacement) { DestroyWindow(window); ShowWindow(replacement, SW_MAXIMIZE); }
        replacingTestViewer = false;
        return 0;
    }
    if (message == WM_DESTROY && !replacingTestViewer) { PostQuitMessage(0); return 0; }
    return DefWindowProcW(window, message, wparam, lparam);
}

int runTestViewer() {
    WNDCLASSW type{};
    type.style = CS_OWNDC | CS_HREDRAW | CS_VREDRAW | CS_DBLCLKS;
    type.lpfnWndProc = testViewerProc; type.hInstance = instance; type.lpszClassName = kTestViewerClass;
    require(RegisterClassW(&type) != 0, "Test viewer class failed");
    HWND viewer = createTestViewer();
    require(viewer != nullptr, "Test viewer creation failed");
    ShowWindow(viewer, SW_MAXIMIZE);
    MSG message{};
    while (GetMessageW(&message, nullptr, 0, 0) > 0) { TranslateMessage(&message); DispatchMessageW(&message); }
    return 0;
}

void pumpFor(DWORD milliseconds) {
    const ULONGLONG end = GetTickCount64() + milliseconds;
    do {
        MSG message{};
        while (PeekMessageW(&message, nullptr, 0, 0, PM_REMOVE)) {
            require(message.message != WM_QUIT, "Cat controller must survive viewer window recreation");
            TranslateMessage(&message); DispatchMessageW(&message);
        }
        Sleep(10);
    } while (GetTickCount64() < end);
}

bool isAbove(HWND first, HWND second) {
    for (HWND window = GetTopWindow(nullptr); window; window = GetWindow(window, GW_HWNDNEXT)) {
        if (window == first) return true;
        if (window == second) return false;
    }
    return false;
}

void crossProcessTest() {
    struct Child {
        PROCESS_INFORMATION process{};
        ~Child() {
            if (process.hProcess) {
                if (HWND window = FindWindowW(kTestViewerClass, nullptr)) PostMessageW(window, WM_CLOSE, 0, 0);
                if (WaitForSingleObject(process.hProcess, 3000) == WAIT_TIMEOUT) TerminateProcess(process.hProcess, 1);
                CloseHandle(process.hProcess);
            }
            if (process.hThread) CloseHandle(process.hThread);
        }
    } child;
    const auto executable = executableDirectory() / L"PfotenblickKatze.exe";
    std::wstring command = L"\"" + executable.wstring() + L"\" --test-viewer";
    STARTUPINFOW startup{}; startup.cb = sizeof(startup);
    require(CreateProcessW(executable.c_str(), command.data(), nullptr, nullptr, FALSE, 0, nullptr,
                           executableDirectory().c_str(), &startup, &child.process) != FALSE, "Cross-process viewer launch failed");
    const ULONGLONG deadline = GetTickCount64() + 5000;
    HWND first = nullptr;
    while (!first && GetTickCount64() < deadline) { first = FindWindowW(kTestViewerClass, nullptr); Sleep(20); }
    require(first != nullptr, "Cross-process viewer missing");
    // This hidden window must not win enumeration over the visible viewer.
    HWND hidden = CreateWindowExW(0, L"STATIC", L"Hidden initialization window", WS_OVERLAPPEDWINDOW,
                                  0, 0, 10000, 10000, nullptr, nullptr, instance, nullptr);
    require(viewerWindow(executable) == first, "Ignore hidden initialization windows");
    DestroyWindow(hidden);

    App app;
    app.path = executable;
    app.elapsed = 1;
    app.start();
    const HWND controller = CreateWindowExW(0, kControllerClass, L"", 0, 0, 0, 0, 0, HWND_MESSAGE, nullptr, instance, &app);
    require(controller != nullptr, "Cross-process controller missing");
    SetTimer(controller, kTimer, 62, nullptr);
    pumpFor(700);
    require(app.overlay && IsWindowVisible(app.overlay) && app.renderer.visiblePixels() > 8,
            "Production timer must show actual cat pixels on a maximized external viewer");

    HWND other = CreateWindowExW(0, L"STATIC", L"Other foreground app", WS_OVERLAPPEDWINDOW,
                                 10, 10, 320, 160, nullptr, nullptr, instance, nullptr);
    ShowWindow(other, SW_SHOW); SetForegroundWindow(other);
    SetWindowPos(other, HWND_TOP, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE);
    pumpFor(350);
    require(IsWindowVisible(app.overlay), "Cat must remain on an uncovered viewer caption after focus changes");
    require(isAbove(other, app.overlay), "Cat must not cover another foreground app");
    ShowWindow(app.overlay, SW_HIDE);
    pumpFor(350);
    require(IsWindowVisible(app.overlay) && isAbove(other, app.overlay), "Revealing the cat must preserve the viewer's background z-order");
    DestroyWindow(other);
    PostMessageW(first, kRecreateTestViewer, 0, 0);
    pumpFor(1000);
    require(app.viewer && app.viewer != first && app.overlay && IsWindowVisible(app.overlay),
            "Cat must reattach after the viewer rebuilds its native window");
    require(GetWindow(app.overlay, GW_OWNER) == app.viewer, "Replacement overlay must belong to the new viewer window");
    ShowWindow(app.viewer, SW_MINIMIZE);
    pumpFor(400);
    require(!IsWindowVisible(app.overlay), "Production timer must hide a minimized viewer's cat");
    ShowWindow(app.viewer, SW_RESTORE);
    pumpFor(400);
    require(IsWindowVisible(app.overlay), "Production timer must restore the cat");
    KillTimer(controller, kTimer); DestroyWindow(controller);
}
} // namespace

int WINAPI wWinMain(HINSTANCE module, HINSTANCE, PWSTR, int) {
    instance = module;
    SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
    int argc = 0;
    LPWSTR* argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    bool test = false, testViewer = false;
    fs::path requested;
    for (int n = 1; argv && n < argc; ++n) {
        if (std::wstring(argv[n]) == L"--self-test") test = true;
        else if (std::wstring(argv[n]) == L"--test-viewer") testViewer = true;
        else if (std::wstring(argv[n]) == L"--viewer" && n + 1 < argc) requested = argv[++n];
    }
    if (argv) LocalFree(argv);
    selfTesting = test;
    ULONG_PTR gdiplus = 0;
    Gdiplus::GdiplusStartupInput input;
    if (Gdiplus::GdiplusStartup(&gdiplus, &input, nullptr) != Gdiplus::Ok) return 1;
    int result = 0;
    try {
        registerClasses();
        if (testViewer) result = runTestViewer();
        else if (test) { selfTest(); crossProcessTest(); }
        else {
            App app;
            app.enableLog();
            app.path = requested.empty() ? findViewer() : requested;
            require(isViewer(app.path), "Pfotenblick wurde nicht gefunden. Installiere das Katzen-Update bitte im Ordner deines Pfotenblick-Viewers.");
            app.start();
            const HWND controller = CreateWindowExW(0, kControllerClass, L"", 0, 0, 0, 0, 0, HWND_MESSAGE, nullptr, instance, &app);
            require(controller != nullptr, "Die Katze konnte nicht gestartet werden.");
            require(SetTimer(controller, kTimer, app.interval, nullptr) != 0, "Der Animationstimer konnte nicht gestartet werden.");
            MSG message{};
            BOOL got = 0;
            while ((got = GetMessageW(&message, nullptr, 0, 0)) > 0) { TranslateMessage(&message); DispatchMessageW(&message); }
            result = got < 0 ? 1 : static_cast<int>(message.wParam);
            KillTimer(controller, kTimer);
            DestroyWindow(controller);
        }
    } catch (const std::exception& error) {
        if (test) std::cerr << error.what() << '\n';
        else MessageBoxA(nullptr, error.what(), "Pfotenblick Katze", MB_ICONERROR);
        result = 1;
    }
    Gdiplus::GdiplusShutdown(gdiplus);
    return result;
}
