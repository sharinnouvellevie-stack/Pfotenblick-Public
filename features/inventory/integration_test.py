"""Check idempotent integration into the actual pinned viewer and both XUI languages."""
from pathlib import Path
import hashlib
import sys
from apply_inventory import apply
from check_inventory import check

source = Path(sys.argv[1]).resolve()
target = source / 'indra/newview'
apply(source)
paths = [target / 'CMakeLists.txt', target / 'llviewerfloaterreg.cpp']
paths += [target / f'skins/default/xui/{lang}/{name}.xml'
          for lang in ('en', 'de') for name in ('menu_viewer', 'floater_pfotenblick_inventory', 'panel_pfotenblick_outfit_gallery')]
before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
apply(source)
if before != {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}:
    raise ValueError('Repeated wardrobe integration changed the viewer')
registry = (target / 'llviewerfloaterreg.cpp').read_text()
if registry.count('LLFloaterReg::add("pfotenblick_inventory"') != 1:
    raise ValueError('Ambiguous wardrobe registration')
check(target, require_runtime=False)
print('Wardrobe integration and complete English/German panels passed; repeat integration is unchanged.')
