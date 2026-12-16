import hashlib
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest
from PIL import Image
from make_atlas import key_for
from resource_update import PE, artwork, preserve_codepages, verify_change


def fixture(cat=b'old', other=b'abc'):
    data = bytearray(1536)
    data[:2] = b'MZ'; struct.pack_into('<I', data, 0x3c, 0x80)
    data[0x80:0x84] = b'PE\0\0'
    struct.pack_into('<HHIIIHH', data, 0x84, 0x8664, 2, 0, 0, 0, 240, 0x22)
    optional = 0x98
    struct.pack_into('<H', data, optional, 0x20b)
    struct.pack_into('<I', data, optional+16, 0x1000)
    struct.pack_into('<Q', data, optional+24, 0x140000000)
    struct.pack_into('<HH', data, optional+68, 3, 0x8160)
    struct.pack_into('<II', data, optional+112+16, 0x2000, 512)
    for i, (name, rva, raw, flags) in enumerate([(b'.text',0x1000,512,0x60000020),(b'.rsrc',0x2000,1024,0x40000040)]):
        struct.pack_into('<8sIIIIIIHHI', data, optional+240+i*40, name, 512, rva, 512, raw, 0, 0, 0, 0, flags)
    data[512:1024] = b'x'*512
    root = 1024
    def directory(offset, count):
        struct.pack_into('<IIHHHH', data, root+offset, 0, 0, 0, 0, 0, count)
    directory(0,1); struct.pack_into('<II',data,root+16,10,0x80000000|24)
    directory(24,2)
    struct.pack_into('<II',data,root+40,100,0x80000000|56)
    struct.pack_into('<II',data,root+48,60123,0x80000000|80)
    directory(56,1); struct.pack_into('<II',data,root+72,1033,104)
    directory(80,1); struct.pack_into('<II',data,root+96,1033,120)
    struct.pack_into('<IIII',data,root+104,0x2000+136,len(other),0,0)
    struct.pack_into('<IIII',data,root+120,0x2000+144,len(cat),0,0)
    data[root+136:root+136+len(other)] = other
    data[root+144:root+144+len(cat)] = cat
    return bytes(data)


class ResourceTests(unittest.TestCase):
    def test_only_cat_changes_and_other_resources_stay_identical(self):
        self.assertEqual(verify_change(PE(fixture()),PE(fixture(b'new')),b'new'),[(10,60123,1033)])
    def test_changed_code_other_resource_or_wrong_pixels_are_rejected(self):
        bad = bytearray(fixture(b'new')); bad[512] ^= 1
        for value in [bytes(bad), fixture(b'new',b'bad'), fixture(b'bad')]:
            with self.assertRaises(ValueError):
                verify_change(PE(fixture()),PE(value),b'new')
    def test_bad_pe_and_resource_cycles_are_rejected(self):
        bad = bytearray(fixture()); struct.pack_into('<I',bad,1024+20,0x80000000)
        for value in [b'',b'MZ',bytes(bad)]:
            with self.assertRaises((ValueError,struct.error)):
                PE(value)
    def test_signed_images_cannot_be_modified(self):
        signed = bytearray(fixture()); struct.pack_into('<II',signed,0x98+112+32,1400,8)
        with self.assertRaisesRegex(ValueError,'Signed'):
            verify_change(PE(bytes(signed)),PE(fixture(b'new')),b'new')
    def test_windows_codepage_reset_is_restored_without_changing_payload(self):
        original=bytearray(fixture());struct.pack_into('<I',original,1024+104+8,1252)
        restored=preserve_codepages(PE(bytes(original)),fixture(b'new'))
        self.assertEqual(PE(restored).resources[(10,100,1033)],(1252,b'abc'))
        verify_change(PE(bytes(original)),PE(restored),b'new')
        with self.assertRaisesRegex(ValueError,'payload'):
            preserve_codepages(PE(bytes(original)),fixture(b'new',b'bad'))


class ArtworkTests(unittest.TestCase):
    def test_actual_atlas_matches_native_cells_and_contains_distinct_walk_poses(self):
        spec, png = artwork()
        with Image.open(io.BytesIO(png)) as image:
            hashes=[]
            for frame in range(161):
                tile=image.crop(((frame%16)*180,(frame//16)*93,(frame%16+1)*180,(frame//16+1)*93))
                self.assertGreater(tile.getchannel('A').getextrema()[1],249)
                if 2 <= frame <= 9: hashes.append(hashlib.sha256(tile.tobytes()).hexdigest())
            self.assertEqual(len(set(hashes)),8)
            rest=image.crop((54%16*180,54//16*93,(54%16+1)*180,(54//16+1)*93)).tobytes()
            for frame in range(52,81):
                self.assertEqual(image.crop((frame%16*180,frame//16*93,(frame%16+1)*180,(frame//16+1)*93)).tobytes(),rest)
        self.assertFalse(spec['native_timing_changed'])
        self.assertEqual(spec['rest_seconds'],120)
    def test_phase_boundaries_and_limits(self):
        self.assertEqual([key_for(i) for i in [2,9,25,51,54,81,139,160]],[0,7,8,11,11,12,15,15])
        for i in [-1,161]:
            with self.assertRaises(ValueError): key_for(i)


if __name__ == '__main__': unittest.main()
