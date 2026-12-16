"""Preflight the real pinned source integration without building the whole viewer."""
from pathlib import Path
import hashlib
import sys
import xml.etree.ElementTree as ET
from apply_homes import apply
from check_homes import check

source=Path(sys.argv[1]).resolve()
apply(source)
newview=source/'indra/newview'
paths=[newview/'CMakeLists.txt',newview/'llviewerfloaterreg.cpp',newview/'app_settings/settings_per_account.xml']
paths.extend(newview/f'skins/default/xui/{lang}/{name}' for lang in ('en','de')
             for name in ('menu_viewer.xml','panel_navigation_bar.xml','floater_pfotenblick_homes.xml'))
before={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
apply(source)
assert before=={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}, 'Repeated integration changed source'
assert newview.joinpath('llviewerfloaterreg.cpp').read_text().count('LLFloaterReg::add("pfotenblick_homes"')==1
assert newview.joinpath('CMakeLists.txt').read_text().count('    pfotenblickhomes.cpp')==1
for lang in ('en','de'):
    xui=newview/f'skins/default/xui/{lang}'
    root=ET.parse(xui/'floater_pfotenblick_homes.xml').getroot()
    assert len(root.findall('panel'))==3
result=check(newview)
print('Home integration passed: idempotent registration, three complete slots, native source, account setting, both language menus and navigation entry points.')
