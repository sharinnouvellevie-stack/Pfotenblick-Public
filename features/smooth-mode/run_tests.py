"""Local preflight without a full viewer SDK or CMake installation."""
from pathlib import Path
import argparse
import shutil
import subprocess
import tempfile
from integration_test import integration

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('source', type=Path)
args = parser.parse_args()
integration(args.source.resolve())
here = Path(__file__).resolve().parent
compiler = shutil.which('g++') or shutil.which('clang++')
if not compiler:
    raise SystemExit('Use CMake/CTest with the Windows compiler after running integration_test.py')
with tempfile.TemporaryDirectory() as temporary:
    for name in ('native', 'protection', 'atomic_file'):
        executable = Path(temporary) / ('smooth-' + name)
        subprocess.run([compiler, '-std=c++20', '-Wall', '-Wextra', '-Werror', '-Wno-unused-parameter',
                        '-I', str(here / 'generated'), str(here / f'{name}_test.cpp'), '-o', str(executable)], check=True)
        subprocess.run([str(executable)], check=True)
