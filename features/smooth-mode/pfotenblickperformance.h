// SPDX-License-Identifier: LGPL-2.1-or-later
#pragma once
namespace pfotenblick {
// Recovery runs after configuration loading, before settings reach the renderer.
void recoverSmoothMode();
// UI binding connects only after the viewer and its settings listeners exist.
void initSmoothMode();
void shutdownSmoothMode();
}
