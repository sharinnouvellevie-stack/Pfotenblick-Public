// Pfotenblick's title-bar cat runs inside the viewer's own window thread.
#ifndef NOMINMAX
#define NOMINMAX
#endif
#ifndef _WIN32_WINNT
#define _WIN32_WINNT 0x0601
#endif
#include <windows.h>
#include <dwmapi.h>
#include <objidl.h>
#include <gdiplus.h>
#include <algorithm>
#include <cmath>
#include <cstring>
#include <memory>
#include <stdexcept>
#include "animation.h"
#include "integrated_cat.h"

namespace pfotenblick {
namespace {
constexpr wchar_t kStateProperty[] = L"Pfotenblick.IntegratedCat.State";
constexpr wchar_t kOverlayClass[] = L"PfotenblickIntegratedTitlebarCat";
constexpr UINT_PTR kTimer = 0x50464341;
void require(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

// Firestorm compiles with WINVER/_WIN32_WINNT=0x0601. Resolve modern DPI
// entry points at runtime while retaining those SDK and ABI settings.
UINT windowDpi(HWND window) {
    using Function = UINT (WINAPI*)(HWND);
    static const auto function = reinterpret_cast<Function>(GetProcAddress(GetModuleHandleW(L"user32.dll"), "GetDpiForWindow"));
    const UINT dpi = function ? function(window) : 96;
    return dpi ? dpi : 96;
}

int metricForDpi(int metric, UINT dpi) {
    using Function = int (WINAPI*)(int, UINT);
    static const auto function = reinterpret_cast<Function>(GetProcAddress(GetModuleHandleW(L"user32.dll"), "GetSystemMetricsForDpi"));
    return function ? function(metric, dpi) : GetSystemMetrics(metric);
}

bool captionMetrics(NONCLIENTMETRICSW& metrics, UINT dpi) {
    using Function = BOOL (WINAPI*)(UINT, UINT, PVOID, UINT, UINT);
    static const auto function = reinterpret_cast<Function>(GetProcAddress(GetModuleHandleW(L"user32.dll"), "SystemParametersInfoForDpi"));
    if (function) return function(SPI_GETNONCLIENTMETRICS, sizeof(metrics), &metrics, 0, dpi) != FALSE;
    return SystemParametersInfoW(SPI_GETNONCLIENTMETRICS, sizeof(metrics), &metrics, 0) != FALSE;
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
    const UINT dpi = windowDpi(viewer);
    const auto scaled = [dpi](int value) { return MulDiv(value, static_cast<int>(dpi), 96); };
    if (!titleInfo) {
        WINDOWINFO windowInfo{};
        windowInfo.cbSize = sizeof(windowInfo);
        if (!GetWindowInfo(viewer, &windowInfo)) return {};
        const int border = static_cast<int>(windowInfo.cxWindowBorders);
        info.rcTitleBar = {window.left + border + metricForDpi(SM_CXSMICON, dpi),
                          windowInfo.rcClient.top - metricForDpi(SM_CYCAPTION, dpi),
                          window.right - border, windowInfo.rcClient.top};
    }
    if (IsZoomed(viewer)) {
        MONITORINFO monitor{};
        monitor.cbSize = sizeof(monitor);
        if (GetMonitorInfoW(MonitorFromWindow(viewer, MONITOR_DEFAULTTONEAREST), &monitor))
            info.rcTitleBar.top = std::max(info.rcTitleBar.top, monitor.rcWork.top);
    }
    RECT buttons{};
    int buttonsLeft = info.rcTitleBar.right - 3 * metricForDpi(SM_CXSIZE, dpi);
    if (SUCCEEDED(DwmGetWindowAttribute(viewer, DWMWA_CAPTION_BUTTON_BOUNDS, &buttons, sizeof(buttons))) && buttons.right > buttons.left)
        buttonsLeft = window.left + buttons.left;

    NONCLIENTMETRICSW metrics{};
    metrics.cbSize = sizeof(metrics);
    HFONT font = nullptr;
    if (captionMetrics(metrics, dpi)) font = CreateFontIndirectW(&metrics.lfCaptionFont);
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
        const HINSTANCE instance = GetModuleHandleW(nullptr);
        const HRSRC resource = FindResourceW(GetModuleHandleW(nullptr), MAKEINTRESOURCEW(60123), MAKEINTRESOURCEW(10));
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


struct Cat {
    HWND viewer = nullptr, overlay = nullptr;
    ULONG_PTR gdiplus = 0;
    std::unique_ptr<Renderer> renderer;
    ULONGLONG previous = GetTickCount64();
    double elapsed = 0;
    UINT interval = 250;
    bool ticking = false, disabled = false;
    int lastFrame = -1, lastX = 0, lastY = 0, lastHeight = 0;
    BYTE lastAlpha = 0;

    ~Cat() {
        if (viewer && IsWindow(viewer)) KillTimer(viewer, kTimer);
        if (overlay && IsWindow(overlay)) DestroyWindow(overlay);
        renderer.reset();
        if (gdiplus) Gdiplus::GdiplusShutdown(gdiplus);
    }

    void init(HWND owner) {
        viewer = owner;
        Gdiplus::GdiplusStartupInput input;
        require(Gdiplus::GdiplusStartup(&gdiplus, &input, nullptr) == Gdiplus::Ok, "Cat graphics initialization failed");
        renderer = std::make_unique<Renderer>();
        const HINSTANCE module = GetModuleHandleW(nullptr);
        WNDCLASSW type{};
        type.hInstance = module;
        type.lpfnWndProc = overlayProc;
        type.lpszClassName = kOverlayClass;
        if (!RegisterClassW(&type)) require(GetLastError() == ERROR_CLASS_ALREADY_EXISTS, "Cat window class registration failed");
        overlay = CreateWindowExW(WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW,
                                  kOverlayClass, L"", WS_POPUP, 0, 0, 1, 1, owner, nullptr, module, nullptr);
        require(overlay != nullptr, "Cat overlay creation failed");
        require(SetTimer(viewer, kTimer, interval, nullptr) != 0, "Cat timer creation failed");
    }

    void tick() {
        if (disabled || ticking || !IsWindow(viewer) || !IsWindow(overlay)) return;
        ticking = true;
        struct Reset { bool& value; ~Reset() { value = false; } } reset{ticking};
        const ULONGLONG now = GetTickCount64();
        const double delta = std::min(.25, (now - previous) / 1000.0);
        previous = now;
        const auto layout = captionLayout(viewer);
        if (layout.visible) elapsed += delta;
        const auto pose = poseAt(elapsed);
        const bool show = layout.visible && pose.phase != Phase::Hidden;
        if (show) {
            const int x = xFor(pose, layout);
            const BYTE alpha = static_cast<BYTE>(std::lround(pose.opacity * 255));
            if (lastFrame != pose.frame || lastX != x || lastY != layout.top ||
                lastHeight != layout.height || lastAlpha != alpha || !IsWindowVisible(overlay)) {
                renderer->present(overlay, layout, pose);
                lastFrame = pose.frame; lastX = x; lastY = layout.top;
                lastHeight = layout.height; lastAlpha = alpha;
            }
            if (!IsWindowVisible(overlay)) {
                const HWND predecessor = GetWindow(viewer, GW_HWNDPREV);
                UINT flags = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_NOOWNERZORDER | SWP_SHOWWINDOW;
                if (predecessor == overlay) flags |= SWP_NOZORDER;
                require(SetWindowPos(overlay, predecessor ? predecessor : HWND_TOP, 0, 0, 0, 0, flags) != FALSE,
                        "Cat overlay could not be shown");
            }
        } else if (IsWindowVisible(overlay)) ShowWindow(overlay, SW_HIDE);
        const UINT wanted = layout.visible && pose.phase != Phase::Rest ? 62 : 250;
        if (wanted != interval) { interval = wanted; SetTimer(viewer, kTimer, interval, nullptr); }
    }

    void stop() noexcept {
        disabled = true;
        KillTimer(viewer, kTimer);
        if (overlay && IsWindow(overlay)) ShowWindow(overlay, SW_HIDE);
    }
};

Cat* stateFor(HWND viewer) {
    return reinterpret_cast<Cat*>(GetPropW(viewer, kStateProperty));
}
} // namespace

bool attachTitlebarCat(HWND viewer) noexcept {
    if (!IsWindow(viewer) || GetWindowThreadProcessId(viewer, nullptr) != GetCurrentThreadId()) return false;
    if (stateFor(viewer)) return true;
    try {
        auto cat = std::make_unique<Cat>();
        cat->init(viewer);
        require(SetPropW(viewer, kStateProperty, cat.get()) != FALSE, "Cat state registration failed");
        cat.release();
        return true;
    } catch (const std::exception& error) {
        OutputDebugStringA(error.what());
        OutputDebugStringA("\n");
        return false;
    } catch (...) {
        OutputDebugStringA("Pfotenblick cat could not start\n");
        return false;
    }
}

void detachTitlebarCat(HWND viewer) noexcept {
    if (GetWindowThreadProcessId(viewer, nullptr) != GetCurrentThreadId()) return;
    auto* cat = reinterpret_cast<Cat*>(RemovePropW(viewer, kStateProperty));
    delete cat;
}

bool handleTitlebarCatMessage(HWND viewer, UINT message, WPARAM wparam, LPARAM) noexcept {
    if (message == WM_NCDESTROY) { detachTitlebarCat(viewer); return false; }
    auto* cat = stateFor(viewer);
    if (!cat) return false;
    if ((message == WM_TIMER && wparam == kTimer) || message == WM_SIZE ||
        message == WM_WINDOWPOSCHANGED || message == WM_SHOWWINDOW || message == WM_DPICHANGED) {
        try { cat->tick(); }
        catch (const std::exception& error) { OutputDebugStringA(error.what()); cat->stop(); }
        catch (...) { cat->stop(); }
        return message == WM_TIMER;
    }
    return false;
}

#ifdef PFOTENBLICK_CAT_TESTING
CatTestSnapshot titlebarCatSnapshot(HWND viewer) noexcept {
    auto* cat = stateFor(viewer);
    if (!cat) return {};
    return {cat->overlay, cat->elapsed, cat->lastFrame, cat->renderer ? cat->renderer->visiblePixels() : 0};
}
#endif
} // namespace pfotenblick

