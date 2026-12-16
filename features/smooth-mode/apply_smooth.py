"""Integrate reversible tuning into the exact Firestorm lifecycle and UI."""
from pathlib import Path
import shutil
import sys
from prepare_smooth import stage
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from source_integration import ensure_cmake_entries

PROTECTION = '''    // Pfotenblick protects geometry AND shadows of render exceptions.
    static LLCachedControl<bool> pfotenblick_smooth_mode(gSavedSettings, "PfotenblickSmoothModeActive");
    if (pfotenblick_smooth_mode &&
        (isSelf() || mVisuallyMuteSetting == AV_ALWAYS_RENDER ||
         (complexity_render_mode > AV_RENDER_LIMIT_BY_COMPLEXITY && isBuddy())))
    {
        const bool rebuild = mTooSlow || mTooSlowWithoutShadows;
        mTooSlow = false;
        mTooSlowWithoutShadows = false;
        if (mTuned) { --LLPerfStats::tunedAvatars; mTuned = false; }
        if (rebuild) gPipeline.markRebuild(mDrawable, LLDrawable::REBUILD_GEOMETRY);
        return;
    }
    // End Pfotenblick render protection'''


def replace_once(path, before, after):
    text = path.read_text(encoding='utf-8')
    if after in text:
        return
    if text.count(before) != 1:
        raise ValueError(f'Smooth-mode integration anchor changed: {path.name}: {before[:80]}')
    path.write_text(text.replace(before, after), encoding='utf-8')


def apply(source):
    target = source / 'indra/newview'
    here = Path(__file__).resolve().parent
    for filename in ('smooth_mode.h', 'atomic_file.h', 'pfotenblickperformance.h', 'pfotenblickperformance.cpp'):
        shutil.copyfile(here / filename, target / filename)
    ensure_cmake_entries(target / 'CMakeLists.txt', '    fsfloatergrouptitles.cpp', ('pfotenblickperformance.cpp',))
    ensure_cmake_entries(target / 'CMakeLists.txt', '    fsfloatergrouptitles.h',
                         ('pfotenblickperformance.h', 'smooth_mode.h', 'atomic_file.h'))
    app = target / 'llappviewer.cpp'
    anchor = '#include "llappviewer.h"'
    replace_once(app, anchor, anchor + '\n#include "pfotenblickperformance.h"')
    anchor = '    LL_INFOS("InitInfo") << "Configuration initialized." << LL_ENDL ;'
    replace_once(app, anchor, anchor + '\n    pfotenblick::recoverSmoothMode();')
    anchor = '    // initWindow also initializes the Feature List, so now we can initialize this global.'
    replace_once(app, anchor, '    pfotenblick::initSmoothMode();\n\n' + anchor)
    anchor = 'bool LLAppViewer::cleanup()\n{'
    replace_once(app, anchor, anchor + '\n    pfotenblick::shutdownSmoothMode();')
    avatar = target / 'llvoavatar.cpp'
    anchor = '    bool changed_slow_state{false}; // <FS:Beq> Post LL merge, force dirty when slowness state changes'
    text = avatar.read_text(encoding='utf-8')
    begin = '    // Pfotenblick protects geometry AND shadows of render exceptions.'
    end = '    // End Pfotenblick render protection'
    if begin in text:
        if text.count(begin) != 1 or text.count(end) != 1:
            raise ValueError('Ambiguous existing Pfotenblick render protection')
        start = text.index(begin)
        stop = text.index(end, start) + len(end)
        updated = text[:start] + PROTECTION + text[stop:]
        if updated != text:
            avatar.write_text(updated, encoding='utf-8')
    else:
        replace_once(avatar, anchor, anchor + '\n\n' + PROTECTION)
    stage(target, target, require_runtime=False)
    print('Reversible smooth mode integrated: lifecycle recovery, protected avatars, menu and performance-window toggle.')
