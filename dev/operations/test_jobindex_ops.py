"""Offline regressions: python -m unittest discover -s dev/operations -p 'test_*.py'."""

import argparse
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch


spec = importlib.util.spec_from_file_location("jobindex_operations", Path(__file__).with_name("jobindex_ops.py"))
ops = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ops)


class OperationSafetyTests(unittest.TestCase):
    def test_target_rejects_production_or_shell_names(self):
        for value in ("jobindex-db-1", "jobindex-restore-../database", "jobindex-restore-x;rm", "jobindex-restore-", "jobindex-restore-X"):
            with self.subTest(value=value), self.assertRaises(argparse.ArgumentTypeError):
                ops.target(value)
        self.assertEqual(ops.target("jobindex-restore-local-123"), "jobindex-restore-local-123")

    def test_database_rejects_connection_strings_and_options(self):
        for value in ("postgresql://host/private", "--dbname=postgres", "db;DROP DATABASE x", "../db"):
            with self.subTest(value=value), self.assertRaises(argparse.ArgumentTypeError):
                ops.database(value)

    def test_confirmation_is_operation_specific(self):
        with self.assertRaises(ValueError):
            ops.confirm(argparse.Namespace(operation="restore", confirm="backup"))

    @unittest.skipUnless(os.name == "posix", "Protected operations require POSIX ownership/modes")
    def test_protected_files_reject_group_access_and_symlinks(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "identity"
            path.write_text("not-a-real-identity")
            path.chmod(0o600)
            self.assertEqual(ops.protected(path), path)
            path.chmod(0o640)
            with self.assertRaises(ValueError):
                ops.protected(path)
            path.chmod(0o600)
            link = Path(directory) / "link"
            link.symlink_to(path)
            with self.assertRaises(ValueError):
                ops.protected(link)

    @patch.object(ops, "run")
    def test_cleanup_checks_all_labels_before_removing_anything(self, run):
        run.side_effect = [subprocess.CompletedProcess([], 0, "jobindex-restore-a\n"),
                           subprocess.CompletedProcess([], 0, "true\n"),
                           subprocess.CompletedProcess([], 0, "false\n")]
        with self.assertRaises(ValueError):
            ops.cleanup(argparse.Namespace(target="jobindex-restore-a"))
        self.assertFalse(any("rm" in call.args[0] for call in run.call_args_list))


    @unittest.skipUnless(os.name == "posix", "Protected operations require POSIX ownership/modes")
    @patch.object(ops, "pipeline", side_effect=RuntimeError("dump failed"))
    @patch.object(ops, "compose", return_value=["docker", "compose"])
    def test_failed_backup_removes_incomplete_encrypted_output(self, compose, pipeline):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            root.chmod(0o700)
            recipient = root / "recipients"
            recipient.write_text("not-a-real-recipient")
            recipient.chmod(0o600)
            args = argparse.Namespace(directory=str(root), recipients=str(recipient), database="jobindex_dev")
            with self.assertRaises(RuntimeError):
                ops.backup(args)
            self.assertEqual(list(root.iterdir()), [recipient])


if __name__ == "__main__":
    unittest.main()
