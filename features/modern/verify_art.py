"""Verify the installed viewer icons and splash without starting an SL session."""
import sys
import json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'personal-cat'))
from resource_update import PE, TARGET, digest
from branding import splash

folder=Path(sys.argv[1])
manifest=json.loads((folder/'pfotenblick-package.json').read_text(encoding='utf-8'))
pe=PE((folder/manifest['viewer']).read_bytes())
assert digest(pe.data)==manifest['viewer_sha256']
assert not any(k[:2]==TARGET for k in pe.resources)
groups=[k[1] for k in pe.resources if k[0]==14 and isinstance(k[1],int)]
dialogs=[b for k,(_,b) in pe.resources.items() if k[:2]==(5,'SPLASHSCREEN')]
assert dialogs and all(b==splash(min(groups)) for b in dialogs)
assert not any('chase23/' in k for k in manifest['files'])
print('Pfotenblick splash verified, no title bar atlas or loading chase')
