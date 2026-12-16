"""Pack reviewed, generated poses into the existing native frame format."""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
WIDTH, HEIGHT, COLUMNS, FRAMES = 180, 93, 16, 161


def key_for(frame):
    if not 0 <= frame < FRAMES:
        raise ValueError('Frame outside the native atlas')
    if frame < 25:
        return min(7, max(0, frame - 2) % 9)
    if frame < 52:
        return 8 + min(3, (frame - 25) * 4 // 27)
    if frame < 81:
        return 11
    if frame < 140:
        return 12 + min(3, (frame - 81) * 4 // 59)
    return 15


def build(source, destination):
    with Image.open(source) as image:
        image.load()
        if image.size != (1536, 1024) or image.mode != 'RGBA':
            raise ValueError('Expected the reviewed 4 by 4 RGBA pose sheet')
        sheet = image.copy()
    tiles = []
    for row in range(4):
        for column in range(4):
            tile = sheet.crop((column*384, row*256, (column+1)*384, (row+1)*256))
            mask = tile.getchannel('A')
            if mask.getextrema()[1] < 250:
                raise ValueError('A source pose is missing')
            # A common canvas and scale preserve the animation's registration.
            # Only build-format conversion is done here; poses are drawn assets.
            tile = tile.resize((139, 93), Image.Resampling.LANCZOS)
            frame = Image.new('RGBA', (WIDTH, HEIGHT))
            frame.paste(tile, (20, 0))
            tiles.append(frame)
    atlas = Image.new('RGBA', (COLUMNS*WIDTH, 11*HEIGHT))
    mapping = [key_for(frame) for frame in range(FRAMES)]
    for frame, key in enumerate(mapping):
        atlas.paste(tiles[key], ((frame%COLUMNS)*WIDTH, (frame//COLUMNS)*HEIGHT))
    destination.parent.mkdir(parents=True, exist_ok=True)
    atlas.save(destination, optimize=True)
    metadata = {'version': 1, 'kind': 'personal-cat', 'resource_type': 10,
                'resource_id': 60123, 'frames': FRAMES, 'columns': COLUMNS,
                'frame_width': WIDTH, 'frame_height': HEIGHT,
                'keyframes': 16, 'mapping': mapping,
                'atlas_file': destination.name,
                'atlas_sha256': hashlib.sha256(destination.read_bytes()).hexdigest(),
                'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
                'runtime_ai': False, 'native_timing_changed': False,
                'rest_seconds': 120}
    destination.with_suffix('.json').write_text(json.dumps(metadata, indent=2)+'\n', encoding='utf-8')
    return metadata


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.source, args.destination), indent=2))
