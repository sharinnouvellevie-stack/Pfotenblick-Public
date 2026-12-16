"""Replace only the verified cat resource in an unsigned Windows viewer."""
import ctypes
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import struct
import tempfile
from PIL import Image

HERE = Path(__file__).resolve().parent
TARGET = (10, 60123)


def digest(data):
    return hashlib.sha256(data).hexdigest()


class PE:
    def __init__(self, data):
        self.data = data
        def unpack(fmt, offset):
            size = struct.calcsize(fmt)
            if offset < 0 or offset+size > len(data):
                raise ValueError('Truncated PE structure')
            return struct.unpack_from(fmt, data, offset)
        if data[:2] != b'MZ':
            raise ValueError('Missing DOS header')
        pe, = unpack('<I', 0x3c)
        if data[pe:pe+4] != b'PE\0\0':
            raise ValueError('Missing PE signature')
        machine, count, _, _, _, optional_size, flags = unpack('<HHIIIHH', pe+4)
        optional = pe+24
        magic, = unpack('<H', optional)
        if magic != 0x20b or not 1 <= count <= 96 or optional_size < 152:
            raise ValueError('Expected a bounded PE32+ image')
        entry, = unpack('<I', optional+16)
        base, = unpack('<Q', optional+24)
        subsystem, dll_flags = unpack('<HH', optional+68)
        self.identity = (machine, magic, entry, base, subsystem, dll_flags, flags)
        directory = optional+112
        resource_rva, resource_size = unpack('<II', directory+16)
        self.certificate = unpack('<II', directory+32)
        self.sections = []
        for index in range(count):
            offset = optional+optional_size+40*index
            name, virtual_size, rva, size, raw, _, _, _, _, attributes = unpack('<8sIIIIIIHHI', offset)
            if raw+size > len(data):
                raise ValueError('Section outside PE file')
            self.sections.append((name.rstrip(b'\0'), rva, virtual_size, raw, size, attributes))
        self.code = [(name, virtual_size, attributes, digest(data[raw:raw+size]))
                     for name, _, virtual_size, raw, size, attributes in self.sections
                     if not name.startswith(b'.rsrc')]
        end = max(raw+size for _, _, _, raw, size, _ in self.sections)
        self.overlay = data[end:]
        def file_offset(rva, size):
            for _, start, _, raw, available, _ in self.sections:
                if start <= rva and rva-start+size <= available:
                    return raw+rva-start
            raise ValueError('Resource outside backed section data')
        root = file_offset(resource_rva, resource_size)
        self.resources = {}
        self.resource_entries = {}
        visited = set()
        def relative(offset, size):
            if offset < 0 or offset+size > resource_size:
                raise ValueError('Resource directory outside its section')
            return root+offset
        def name_for(value):
            if not value & 0x80000000:
                return value
            offset = value & 0x7fffffff
            length, = unpack('<H', relative(offset, 2))
            start = relative(offset+2, length*2)
            return data[start:start+length*2].decode('utf-16le')
        def visit(offset, path):
            if offset in visited or len(path) >= 3:
                raise ValueError('Cyclic or over-deep resource directory')
            visited.add(offset)
            _, _, _, _, named, ids = unpack('<IIHHHH', relative(offset, 16))
            if named+ids > 65536:
                raise ValueError('Excessive resource entries')
            for index in range(named+ids):
                name, child = unpack('<II', relative(offset+16+index*8, 8))
                key = path+(name_for(name),)
                if child & 0x80000000:
                    visit(child & 0x7fffffff, key)
                else:
                    if len(key) != 3 or key in self.resources:
                        raise ValueError('Invalid resource identity')
                    rva, size, codepage, _ = unpack('<IIII', relative(child, 16))
                    start = file_offset(rva, size)
                    self.resources[key] = (codepage, data[start:start+size])
                    self.resource_entries[key] = root+child
        visit(0, ())


def preserve_codepages(before, changed):
    # EndUpdateResource rebuilds the directory and resets CodePage fields.
    # Restore their original values, without modifying any resource payload.
    after = PE(changed)
    if set(before.resources) != set(after.resources):
        raise ValueError('Resource identities changed')
    result = bytearray(changed)
    for key, (codepage, content) in before.resources.items():
        if key[:2] != TARGET and content != after.resources[key][1]:
            raise ValueError('Unrelated resource payload changed: '+str(key))
        if codepage != after.resources[key][0]:
            struct.pack_into('<I', result, after.resource_entries[key]+8, codepage)
    return bytes(result)


def verify_change(before, after, png):
    if before.certificate != (0, 0) or after.certificate != (0, 0):
        raise ValueError('Signed images are not eligible for this artwork update')
    if before.identity != after.identity or before.code != after.code or before.overlay != after.overlay:
        raise ValueError('Non-resource executable content changed')
    if set(before.resources) != set(after.resources):
        raise ValueError('Resource identities changed')
    targets = [key for key in before.resources if key[:2] == TARGET]
    if not targets:
        raise ValueError('The compiled viewer has no cat resource')
    for key in before.resources:
        if key in targets:
            if after.resources[key][1] != png:
                raise ValueError('Installed cat pixels differ from reviewed artwork')
        elif before.resources[key] != after.resources[key]:
            raise ValueError('An unrelated executable resource changed: '+str(key))
    return targets


def artwork():
    spec = json.loads((HERE/'atlas.json').read_text(encoding='utf-8'))
    png = (HERE/'atlas.png').read_bytes()
    if spec['atlas_sha256'] != digest(png) or spec['frames'] != 161 or spec['runtime_ai']:
        raise ValueError('Personal cat artwork fingerprint or format mismatch')
    with Image.open(io.BytesIO(png)) as image:
        if image.mode != 'RGBA' or image.size != (2880, 1023) or image.getchannel('A').getextrema()[0] != 0:
            raise ValueError('Personal cat must match the native transparent atlas')
    return spec, png


def update_viewer(viewer, expected_sha256):
    if os.name != 'nt':
        raise RuntimeError('The executable resource update must run on Windows')
    spec, png = artwork()
    original = viewer.read_bytes()
    if digest(original) != expected_sha256:
        raise ValueError('Unverified viewer cannot receive artwork')
    before = PE(original)
    if before.certificate != (0, 0):
        raise ValueError('Refusing to alter a signed executable')
    targets = [key for key in before.resources if key[:2] == TARGET]
    if not targets or any(not isinstance(key[2], int) for key in targets):
        raise ValueError('Expected numeric cat resource languages')
    from ctypes import wintypes
    api = ctypes.WinDLL('kernel32', use_last_error=True)
    begin = api.BeginUpdateResourceW
    begin.argtypes = [wintypes.LPCWSTR, wintypes.BOOL]; begin.restype = wintypes.HANDLE
    write = api.UpdateResourceW
    write.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p, wintypes.WORD, ctypes.c_void_p, wintypes.DWORD]
    write.restype = wintypes.BOOL
    end = api.EndUpdateResourceW
    end.argtypes = [wintypes.HANDLE, wintypes.BOOL]; end.restype = wintypes.BOOL
    fd, temporary = tempfile.mkstemp(prefix='.pfotenblick-cat-', suffix='.exe', dir=viewer.parent)
    os.close(fd)
    temporary = Path(temporary)
    handle = None
    try:
        shutil.copyfile(viewer, temporary)
        handle = begin(str(temporary), False)
        if not handle:
            raise ctypes.WinError(ctypes.get_last_error())
        buffer = ctypes.create_string_buffer(png)
        for _, _, language in targets:
            if not write(handle, ctypes.c_void_p(10), ctypes.c_void_p(60123), language, buffer, len(png)):
                raise ctypes.WinError(ctypes.get_last_error())
        if not end(handle, False):
            raise ctypes.WinError(ctypes.get_last_error())
        handle = None
        changed = preserve_codepages(before, temporary.read_bytes())
        verify_change(before, PE(changed), png)
        temporary.write_bytes(changed)
        os.replace(temporary, viewer)
    finally:
        if handle:
            end(handle, True)
        temporary.unlink(missing_ok=True)
    return {'version': 1, 'kind': 'personal-cat', 'resource_id': 60123,
            'original_viewer_sha256': expected_sha256,
            'viewer_sha256': digest(changed), 'atlas_sha256': digest(png),
            'frames': spec['frames'], 'keyframes': spec['keyframes'],
            'native_timing_changed': False, 'rest_seconds': 120,
            'runtime_ai': False, 'non_resource_sections_unchanged': True}
