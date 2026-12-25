"""Read only bounded original fixture basenames; never dereference source URLs."""
import json
import os
from pathlib import Path
import re
import stat

from django.core.management.base import BaseCommand, CommandError

from postings.ingestion import ingest_fixture
from postings.validation import FixtureError, MAX_BYTES, timestamp


FIXTURE_ROOT = Path(__file__).resolve().parents[2] / "fixtures" / "synthetic"


def read_fixture(filename):
    if not isinstance(filename, str) or re.fullmatch(r"[a-z0-9][a-z0-9_-]*\.json", filename) is None:
        raise CommandError("Synthetic ingestion refused: fixture_filename.")
    path = FIXTURE_ROOT / filename
    try:
        before = path.lstat()
        if not stat.S_ISREG(before.st_mode) or path.is_symlink() or before.st_size > MAX_BYTES:
            raise CommandError("Synthetic ingestion refused: fixture_file.")
        flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(path, flags)
        with os.fdopen(fd, "rb") as stream:
            opened = os.fstat(stream.fileno())
            if (not stat.S_ISREG(opened.st_mode) or (before.st_dev, before.st_ino) != (opened.st_dev, opened.st_ino)):
                raise CommandError("Synthetic ingestion refused: fixture_file.")
            payload = stream.read(MAX_BYTES + 1)
        if len(payload) > MAX_BYTES:
            raise CommandError("Synthetic ingestion refused: input_size.")
        return payload
    except OSError:
        raise CommandError("Synthetic ingestion refused: fixture_file.") from None


class Command(BaseCommand):
    help = "Ingest an original local synthetic fixture using the restricted ingestion profile."

    def add_arguments(self, parser):
        parser.add_argument("fixture", help="Basename slug ending in .json under postings/fixtures/synthetic")
        parser.add_argument("--run-key", required=True)
        parser.add_argument("--observed-at", help="Coordinator observation time, ISO8601 with timezone")

    def handle(self, *args, **options):
        try:
            observed_at = timestamp(options["observed_at"])
        except FixtureError:
            raise CommandError("Synthetic ingestion refused: observed_at.") from None
        run = ingest_fixture(
            "synthetic:canada-tech:v1", options["run_key"], read_fixture(options["fixture"]),
            observed_at=observed_at,
        )
        self.stdout.write(json.dumps({
            "run_id": run.pk, "outcome": run.outcome, "coverage": run.coverage,
            "total_count": run.total_count, "next_index": run.next_index,
            "accepted_count": run.accepted_count, "created_count": run.created_count,
            "changed_count": run.changed_count, "rejected_count": run.rejected_count,
            "stale_count": run.stale_count,
        }, sort_keys=True))
