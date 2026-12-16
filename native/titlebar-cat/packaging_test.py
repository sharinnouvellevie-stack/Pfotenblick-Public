"""Regression checks for the Release layout from Windows run 45126368499."""
from pathlib import Path
import hashlib
import io
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

from complete_package import check_embedded_cat, find_current_build


class NativePackageDiscovery(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "path with spaces" / "firestorm"
        self.release = self.root / "build-vc180-64/newview/Release"
        self.release.mkdir(parents=True)
        self.installer = self.release / "Phoenix-FirestormOS-Pfotenblick_LEGACY-7-3-0-82941_Setup.exe"
        self.viewer = self.release / "FirestormOS-Pfotenblick.exe"
        self.installer.write_bytes(b"native installer")
        self.viewer.write_bytes(b"staged viewer")
        (self.release / "firestorm-bin.exe").write_bytes(b"compiler output")

    def test_actual_layout_with_compiler_and_staged_executables(self):
        self.assertEqual(find_current_build(self.root), (self.installer, self.viewer))

    def test_nested_plugin_installer_does_not_ambiguate_the_viewer(self):
        plugin = self.release / "llplugin/plugins/vendor_Setup.exe"
        plugin.parent.mkdir(parents=True)
        plugin.write_bytes(b"plugin")
        self.assertEqual(find_current_build(self.root), (self.installer, self.viewer))

    def test_missing_staged_viewer_is_reported_with_available_names(self):
        self.viewer.unlink()
        with self.assertRaisesRegex(ValueError, "viewer_exists=False.*firestorm-bin.exe"):
            find_current_build(self.root)

    def test_multiple_native_installers_are_rejected(self):
        (self.release / "Phoenix-FirestormOS-Pfotenblick_AVX2-7-3-0-82941_Setup.exe").touch()
        with self.assertRaisesRegex(ValueError, "installers=2"):
            find_current_build(self.root)

    def test_ambiguous_build_directories_are_rejected(self):
        (self.root / "build-other/newview/Release").mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "Expected one Release directory, found 2"):
            find_current_build(self.root)


class EmbeddedCatValidation(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.expected = Path(self.temporary.name) / "sprite.png"
        Image.new("RGBA", (4, 3), (20, 30, 40, 255)).save(self.expected)

    def check_resource(self, resource):
        with patch("complete_package.subprocess.run") as command:
            command.return_value.stdout = resource
            return check_embedded_cat(Path("viewer.exe"), Path("7z.exe"), self.expected)

    def test_reads_png_bytes_instead_of_platform_specific_listing_text(self):
        resource = self.expected.read_bytes()
        self.assertEqual(self.check_resource(resource), hashlib.sha256(resource).hexdigest())

    def test_missing_png_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "no readable embedded cat PNG"):
            self.check_resource(b"")

    def test_wrong_sprite_pixels_are_rejected(self):
        image = io.BytesIO()
        Image.new("RGBA", (4, 3), (1, 2, 3, 255)).save(image, format="PNG")
        with self.assertRaisesRegex(ValueError, "does not match"):
            self.check_resource(image.getvalue())

    def test_wrong_sprite_dimensions_are_rejected(self):
        image = io.BytesIO()
        Image.new("RGBA", (3, 4), (20, 30, 40, 255)).save(image, format="PNG")
        with self.assertRaisesRegex(ValueError, "does not match"):
            self.check_resource(image.getvalue())


if __name__ == "__main__":
    unittest.main()
