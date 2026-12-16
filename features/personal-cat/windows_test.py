"""Exercise the resource updater on the real compiled native renderer test."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile
from resource_update import PE, artwork, update_viewer, verify_change


def main(executable):
    source = executable.read_bytes()
    with tempfile.TemporaryDirectory(prefix='Pfotenblick Kater ') as directory:
        target=Path(directory)/'Kater Prüfung.exe'
        shutil.copyfile(executable,target)
        try: update_viewer(target,'0'*64)
        except ValueError: pass
        else: raise AssertionError('Unverified executable accepted')
        assert target.read_bytes()==source
        metadata=update_viewer(target,hashlib.sha256(source).hexdigest())
        _,png=artwork()
        verify_change(PE(source),PE(target.read_bytes()),png)
        assert metadata['non_resource_sections_unchanged']
        subprocess.run([str(target)],check=True,timeout=60)
        print('Personal cat passed the real native renderer test after resource replacement; code, other resources and failed-update rollback verified.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('executable',type=Path)
    main(parser.parse_args().executable.resolve(strict=True))
