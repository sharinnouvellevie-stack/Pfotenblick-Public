"""Compile tests use actual adapter methods and the pinned Firestorm callbacks."""
from pathlib import Path
import re


def block(text, anchor):
    match = re.search(anchor, text)
    if match is None:
        raise ValueError(f'Native test anchor missing: {anchor}')
    start = text.index('{', match.start())
    depth = 1
    end = start + 1
    while depth and end < len(text):
        if text[end] == '{': depth += 1
        if text[end] == '}': depth -= 1
        end += 1
    if depth:
        raise ValueError('Incomplete native method')
    return text[match.start():end]


def export(source, output):
    here = Path(__file__).resolve().parent
    target = source / 'indra/newview'
    output.mkdir(parents=True, exist_ok=True)
    header = (target / 'llperfstats.h').read_text(encoding='utf-8')
    tunables = block(header, r'struct Tunables\b') + ';\n'
    (output / 'tunables.inc').write_text(tunables)
    control = (target / 'llviewercontrol.cpp').read_text(encoding='utf-8')
    callbacks = '\n\n'.join(block(control, rf'void {name}\(') for name in (
        'handleTargetFPSChanged', 'handleAutoTuneLockChanged', 'handleAutoTuneFPSChanged',
        'handleRenderAvatarMaxARTChanged'))
    (output / 'callbacks.inc').write_text(callbacks)
    stats = (target / 'llperfstats.cpp').read_text(encoding='utf-8')
    methods = '\n\n'.join(block(stats, rf'void Tunables::{name}\(') for name in (
        'applyUpdates', 'updateRenderCostLimitFromSettings', 'updateSettingsFromRenderCostLimit'))
    (output / 'tunables_methods.inc').write_text(methods)
    adapter = (here / 'pfotenblickperformance.cpp').read_text(encoding='utf-8')
    methods = '\n\n'.join(block(adapter, pattern) for pattern in (
        r'void flush\(', r'SmoothSettings read\(', r'void set\(', r'void assign\('))
    (output / 'adapter.inc').write_text(methods)
    from apply_smooth import PROTECTION
    (output / 'protection.inc').write_text(PROTECTION + '\n')
