"""Exercise the exact generated native binding and prevent the package-7 startup bug."""
import argparse
import hashlib
from pathlib import Path
import xml.etree.ElementTree as ET

from apply_chat import apply, BEGIN, END
from prepare_chat import check, FILES

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("source", type=Path)
args = parser.parse_args()
source = args.source.resolve()
apply(source)
newview = source / "indra/newview"
paths = [newview / "llnavigationbar.cpp", *(newview / name for name in FILES)]
before = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
apply(source)
if before != {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}:
    raise AssertionError("Repeated ChatGPT integration changed the source")
check(newview, require_runtime=False)
native = paths[0].read_text(encoding="utf-8")
if native.count(BEGIN) != 1 or native.count(END) != 1:
    raise AssertionError("Missing or duplicate native click binding")
block = native[native.index(BEGIN) + len(BEGIN):native.index(END)]
if "CommitCallbackRegistry" in block or "Advanced.WebBrowserTest" in block:
    raise AssertionError("The navigation button must not depend on the later menu registry")
if native.index(BEGIN) < native.index('mView = LLUI::getInstance()->getRootView()->getChild<LLView>("navigation_bar");'):
    raise AssertionError("The native binding requires the constructed navigation view")
if '#include "llweb.h"' not in native:
    raise AssertionError("Missing browser include")
for lang in ("en", "de"):
    tree = ET.parse(newview / f"skins/default/xui/{lang}/panel_navigation_bar.xml")
    button = tree.getroot().find(".//button[@name='pfotenblick_chatgpt']")
    if button is None or button.find("button.commit_callback") is not None:
        raise AssertionError("An early navigation callback would restore the startup bug")
generated = Path(__file__).resolve().parent / "generated"
generated.mkdir(exist_ok=True)
(generated / "binding_under_test.inc").write_text(block, encoding="utf-8")
print("ChatGPT integration passed: idempotent native binding, both language entry points, no early menu callback. Exact C++ binding exported for the click test.")
