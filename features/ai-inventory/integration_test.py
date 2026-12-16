"""Exercise native AI integration and complete bilingual sharing controls."""
from pathlib import Path
import hashlib
import sys
from apply_ai import apply,check

repo=Path(__file__).resolve().parents[2]
for feature in ('homes','chatgpt-chat','inventory'):
    sys.path.insert(0,str(repo/'features'/feature))
from apply_homes import apply as apply_homes
from apply_chat import apply as apply_chat
from apply_inventory import apply as apply_inventory


def combined(source):
    for feature in (apply_homes,apply_chat,apply_inventory,apply):feature(source)

source=Path(sys.argv[1]).resolve()
combined(source)
target=source/'indra/newview'
paths=[target/'CMakeLists.txt',target/'pfotenblickai.h',target/'pfotenblickai.cpp']
paths.extend(target/f'skins/default/xui/{lang}/floater_pfotenblick_inventory.xml' for lang in ('en','de'))
hashes={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
for repetition in range(3):
    combined(source)
    assert hashes=={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},'Combined feature integration is not repeatable'
cmake=(target/'CMakeLists.txt').read_text().splitlines()
for name in ('pfotenblickhomes.cpp','pfotenblickhomes.h','home_slots.h','pfotenblickinventory.cpp','pfotenblickinventory.h','duplicate_images.h','pfotenblickai.cpp','pfotenblickai.h'):
    assert cmake.count('    '+name)==1,f'Duplicate or missing native source entry: {name}'
check(target,require_runtime=False)
print('Combined homes, ChatGPT, wardrobe and AI integration passed across four cycles; all source/header entries unique and bilingual UI stable.')
