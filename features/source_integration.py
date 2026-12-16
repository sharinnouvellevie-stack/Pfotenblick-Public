"""Maintain independent CMake source entries across composable viewer features."""


def ensure_cmake_entries(path, anchor, entries):
    text=path.read_text(encoding='utf-8')
    lines=text.splitlines()
    expected=['    '+name for name in entries]
    # Earlier combined integrations could duplicate one feature's header list.
    # Repair only these explicitly owned entries, leaving every other line alone.
    seen=set();clean=[]
    for line in lines:
        if line in expected:
            if line in seen:continue
            seen.add(line)
        clean.append(line)
    if clean.count(anchor)!=1:
        raise ValueError(f'CMake integration anchor missing or ambiguous: {path}: {anchor!r}')
    position=clean.index(anchor)+1
    for entry in expected:
        if entry in clean:
            position=clean.index(entry)+1
        else:
            clean.insert(position,entry);position+=1
    updated='\n'.join(clean)+'\n'
    if updated!=text:path.write_text(updated,encoding='utf-8')
