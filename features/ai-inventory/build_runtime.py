"""Build and preflight the exact Windows companion."""
from pathlib import Path
import hashlib
import importlib.metadata
import json
import shutil
import subprocess
import sys
import urllib.request
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BUILD = ROOT / 'build/ai-inventory'
OUTPUT = BUILD / 'runtime'


def main():
    if sys.platform != 'win32':
        raise RuntimeError('The final companion must be built on Windows')
    spec = json.loads((HERE / 'runtime.json').read_text())
    OUTPUT.mkdir(parents=True, exist_ok=True)
    destination = OUTPUT / 'pfotenblick-ai'
    destination.mkdir(exist_ok=True)
    subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--onefile', '--windowed',
                    '--name', 'PfotenblickKI', '--paths', str(HERE), '--icon', str(ROOT / 'native/titlebar-cat/assets/neko.ico'),
                    '--distpath', str(OUTPUT), '--workpath', str(BUILD / 'pyinstaller'), '--specpath', str(BUILD), str(HERE / 'helper.py')], check=True)
    notices = OUTPUT / 'LICENSES/Pfotenblick-KI'
    notices.mkdir(parents=True, exist_ok=True)
    for package in ('Pillow', 'PyInstaller', 'pyinstaller-hooks-contrib'):
        distribution = importlib.metadata.distribution(package)
        for file in distribution.files or []:
            if ('license' in str(file).lower() or 'copying' in str(file).lower()) and file.name.lower().endswith(('.txt', '.md', 'license')):
                source = Path(distribution.locate_file(file))
                if source.is_file():
                    shutil.copyfile(source, notices / (package + '-' + file.name))
    for source in (Path(sys.base_prefix) / 'LICENSE.txt', Path(sys.base_prefix) / 'tcl/tcl8.6/license.terms', Path(sys.base_prefix) / 'tcl/tk8.6/license.terms'):
        if source.is_file():
            shutil.copyfile(source, notices / (source.parent.name + '-' + source.name))
    (notices / 'NOTICE.txt').write_text('Pfotenblick: local wardrobe file for ChatGPT\n\n'
        'The default workflow prepares a local attachment from the explicitly selected wardrobe snapshot.\n'
        'There is no automatic upload, account login or model API in this workflow.\n'
        f"PyInstaller {spec['pyinstaller']}: https://pyinstaller.org (GPL with bootloader distribution exception)\n"
        'Python runtime: https://www.python.org (PSF License)\n'
        'Pillow: https://python-pillow.org (HPND)\n'
        'Tcl/Tk: https://www.tcl.tk (Tcl/Tk licenses)\n'
        'The included license files retain the component notices.\n', encoding='utf-8')
    local_spec = {'version': 1, 'default_mode': 'local_file', 'auto_prepare': True,
                  'requires_github': False, 'automatic_upload': False, 'max_images': 12,
                  'small_list_format': 'txt', 'photo_or_large_list_format': 'zip',
                  'individual_files_fallback': True, 'legacy_github_optional': False}
    (destination / 'local-sharing.json').write_text(json.dumps(local_spec, indent=2), encoding='utf-8')
    subprocess.run([str(OUTPUT / 'PfotenblickKI.exe'), '--self-test'], check=True, timeout=60)
    files = {p.relative_to(OUTPUT).as_posix(): hashlib.file_digest(p.open('rb'), 'sha256').hexdigest() for p in sorted(OUTPUT.rglob('*')) if p.is_file()}
    (BUILD / 'runtime-hashes.json').write_text(json.dumps(files, indent=2))
    print(f'Local-file companion passed its frozen GUI self-test without GitHub CLI ({len(files)} runtime files).')


if __name__ == '__main__':
    main()
