"""Offline regression checks for source pins and the shared-theme output contract."""
from pathlib import Path
import tempfile
import unittest
from shared_theme import SOURCE_ASSETS, FONT_PATHS, LICENSE_PATHS, STYLESHEET_STUB, write_shared_theme, validate_shared_theme

ROOT = Path(__file__).resolve().parents[1]

class SharedThemeTests(unittest.TestCase):
    def fixture(self, root):
        source = root / "source"
        out = root / "output"
        for relative in SOURCE_ASSETS:
            target = source / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / relative).read_bytes())
        out.mkdir()
        for relative in FONT_PATHS + LICENSE_PATHS:
            target = out / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((source / relative).read_bytes())
        return source, out

    def test_migration_keeps_sources_and_licences(self):
        with tempfile.TemporaryDirectory() as temporary:
            source, out = self.fixture(Path(temporary))
            before = {p: (source / p).read_bytes() for p in SOURCE_ASSETS}
            write_shared_theme(source, out)
            validate_shared_theme(source, out, SOURCE_ASSETS["styles.css"][1])
            self.assertEqual((out / "styles.css").read_bytes(), STYLESHEET_STUB)
            self.assertTrue(all((source / p).read_bytes() == b for p, b in before.items()))
            self.assertTrue(all(not (out / p).exists() for p in FONT_PATHS))
            self.assertTrue(all((out / p).read_bytes() == before[p] for p in LICENSE_PATHS))
            write_shared_theme(source, out)
            validate_shared_theme(source, out, SOURCE_ASSETS["styles.css"][1])

    def test_source_drift_fails_before_output_changes(self):
        for relative in ("styles.css",) + FONT_PATHS + LICENSE_PATHS:
            with self.subTest(relative=relative), tempfile.TemporaryDirectory() as temporary:
                source, out = self.fixture(Path(temporary))
                before = {p: (out / p).read_bytes() for p in FONT_PATHS + LICENSE_PATHS}
                target = source / relative
                target.write_bytes(target.read_bytes() + b"x")
                with self.assertRaises(AssertionError):
                    write_shared_theme(source, out)
                self.assertTrue(all((out / p).read_bytes() == b for p, b in before.items()))
                self.assertFalse((out / "styles.css").exists())

    def test_unreviewed_stale_font_is_preserved(self):
        with tempfile.TemporaryDirectory() as temporary:
            source, out = self.fixture(Path(temporary))
            target = out / FONT_PATHS[1]
            target.write_bytes(b"unreviewed output")
            with self.assertRaises(AssertionError):
                write_shared_theme(source, out)
            self.assertEqual(target.read_bytes(), b"unreviewed output")
            self.assertTrue((out / FONT_PATHS[0]).exists())

    def test_artifact_import_duplicates_and_licences_are_checked(self):
        for mutation in ("import", "font", "licence", "theme-pin"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as temporary:
                source, out = self.fixture(Path(temporary))
                write_shared_theme(source, out)
                theme = SOURCE_ASSETS["styles.css"][1]
                if mutation == "import":
                    (out / "styles.css").write_bytes(b'@import url("https://unexpected.invalid/");')
                elif mutation == "font":
                    (out / FONT_PATHS[0]).write_bytes((source / FONT_PATHS[0]).read_bytes())
                elif mutation == "licence":
                    (out / LICENSE_PATHS[0]).write_bytes(b"changed")
                else:
                    theme = "0" * 64
                with self.assertRaises(AssertionError):
                    validate_shared_theme(source, out, theme)

if __name__ == "__main__":
    unittest.main()
