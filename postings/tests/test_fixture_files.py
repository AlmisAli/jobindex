import tempfile
from pathlib import Path
from unittest.mock import patch

from django.core.management.base import CommandError
from django.test import SimpleTestCase

from postings.management.commands.ingest_synthetic import read_fixture
from postings.validation import MAX_BYTES


class FixtureFileTests(SimpleTestCase):
    def test_only_slug_basenames_are_accepted(self):
        for name in (
            "../original-baseline.json", "./original-baseline.json", "/tmp/fixture.json",
            "C:\\fixtures\\sample.json", "\\\\server\\share\\sample.json",
            "https://fiction.invalid/sample.json", "a/b.json", "a\\b.json",
            "a.json:stream", "original-baseline.json\x00", "a..json", "UPPER.json",
        ):
            with self.subTest(name=name), self.assertRaisesMessage(CommandError, "fixture_filename"):
                read_fixture(name)

    def test_oversized_missing_and_nonregular_files_are_refused_privately(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "large.json").write_bytes(b" " * (MAX_BYTES + 1))
            (root / "directory.json").mkdir()
            with patch("postings.management.commands.ingest_synthetic.FIXTURE_ROOT", root):
                for filename in ("large.json", "missing.json", "directory.json"):
                    with self.subTest(filename=filename), self.assertRaises(CommandError) as caught:
                        read_fixture(filename)
                    self.assertNotIn(directory, str(caught.exception))

    def test_symlink_is_refused_even_for_target_inside_fixture_root(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "target.json").write_bytes(b"{}")
            try:
                (root / "link.json").symlink_to(root / "target.json")
            except (OSError, NotImplementedError):
                self.skipTest("Creating symlinks requires platform privileges")
            with patch("postings.management.commands.ingest_synthetic.FIXTURE_ROOT", root):
                with self.assertRaisesMessage(CommandError, "fixture_file"):
                    read_fixture("link.json")
