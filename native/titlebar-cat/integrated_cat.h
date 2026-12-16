#pragma once

#include <windows.h>
#include <cstddef>

namespace pfotenblick {

// All calls run on the thread that owns the viewer window.
bool attachTitlebarCat(HWND viewer) noexcept;
void detachTitlebarCat(HWND viewer) noexcept;
bool handleTitlebarCatMessage(HWND viewer, UINT message, WPARAM wparam, LPARAM lparam) noexcept;

#ifdef PFOTENBLICK_CAT_TESTING
struct CatTestSnapshot { HWND overlay; double elapsed; int frame; std::size_t visiblePixels; };
CatTestSnapshot titlebarCatSnapshot(HWND viewer) noexcept;
#endif

}
