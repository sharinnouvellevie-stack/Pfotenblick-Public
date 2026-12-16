"""Stage the personal-cat portrait as a cache-safe Windows application icon."""
import hashlib
from pathlib import Path
import shutil

from PIL import Image


def stage(repo: Path, output: Path):
    original = repo / "native/titlebar-cat/assets/neko.ico"
    digest = hashlib.sha256(original.read_bytes()).hexdigest()
    with Image.open(original) as icon:
        sizes = sorted(icon.ico.sizes())
        if icon.format != "ICO" or sizes != [(16, 16), (32, 32), (48, 48), (256, 256)]:
            raise ValueError("The cat icon must include all four Windows icon sizes")
        for size in sizes:
            if icon.ico.getimage(size).convert("RGBA").getextrema()[3][0] != 0:
                raise ValueError(f"The cat icon must have a transparent background: {size}")
    filename = f"Pfotenblick-Katze-{digest[:12]}.ico"
    output.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(original, output / filename)
    return {"version": 1, "file_name": filename, "sha256": digest,
            "sizes": [size[0] for size in sizes], "icon_index": 0,
            "legacy_shortcuts": True, "installer_icon": True,
            "artwork": "personal-cat-portrait", "shortcut_name": "Pfotenblick"}
