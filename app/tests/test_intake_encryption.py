from io import BytesIO
import stat
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile

from cryptography.fernet import Fernet

from intake import (
    _document_entries,
    _file_cipher,
    delete_user_documents,
    encrypt_existing_documents,
    get_user_document,
    store_documents,
)


class FakeCursor:
    def __init__(self, rows=None, row=None, fail_update=False):
        self.rows = rows or []
        self.row = row
        self.fail_update = fail_update
        self.statements = []

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def execute(self, query, params=None):
        self.statements.append((query, params))
        if self.fail_update and query.startswith("UPDATE"):
            raise RuntimeError("simulated database failure")

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return self.row


class FakeConnection:
    def __init__(self, cursor):
        self.fake_cursor = cursor

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def cursor(self):
        return self.fake_cursor


class FileEncryptionTests(unittest.TestCase):
    def setUp(self):
        self.key = Fernet.generate_key().decode("ascii")
        self.cipher = Fernet(self.key.encode("ascii"))

    def test_invalid_key_reports_fernet_format_requirement(self):
        with self.assertRaisesRegex(ValueError, "URL-safe base64 Fernet key"):
            _file_cipher("not-a-fernet-key")

    def test_appledouble_files_are_ignored_in_uploads_and_zip_archives(self):
        archive_content = BytesIO()
        with ZipFile(archive_content, "w", ZIP_DEFLATED) as archive:
            archive.writestr("__MACOSX/._archive-note.txt", b"metadata")
            archive.writestr("documents/archive-note.txt", b"valid archive file")

        documents, rejected = _document_entries(
            [
                ("._manual-note.txt", b"metadata"),
                ("manual-note.txt", b"valid manual file"),
                ("mac-upload.zip", archive_content.getvalue()),
            ]
        )

        self.assertEqual(
            documents,
            [
                ("manual-note.txt", b"valid manual file"),
                ("archive-note.txt", b"valid archive file"),
            ],
        )
        self.assertEqual(rejected, [])

    def test_existing_plaintext_file_is_migrated_and_permissions_restricted(self):
        user_id = uuid4()
        document_id = uuid4()
        original = b"private patient document"
        with TemporaryDirectory() as upload_dir:
            user_dir = Path(upload_dir) / str(user_id)
            user_dir.mkdir()
            document_path = user_dir / "document.txt"
            document_path.write_bytes(original)
            cursor = FakeCursor(rows=[(document_id, user_id, document_path.name, "people")])

            with patch("intake.get_db_connection", return_value=FakeConnection(cursor)):
                migrated = encrypt_existing_documents(upload_dir, self.key)

            encrypted = document_path.read_bytes()
            self.assertEqual(migrated, 1)
            self.assertNotEqual(encrypted, original)
            self.assertEqual(self.cipher.decrypt(encrypted), original)
            self.assertEqual(stat.S_IMODE(document_path.stat().st_mode), 0o600)
            self.assertTrue(any("is_encrypted = TRUE" in query for query, _params in cursor.statements))

    def test_pet_plaintext_file_migration_uses_pet_directory_and_table(self):
        user_id = uuid4()
        document_id = uuid4()
        original = b"private pet document"
        with TemporaryDirectory() as upload_dir:
            pet_dir = Path(upload_dir) / str(user_id) / "pets"
            pet_dir.mkdir(parents=True)
            document_path = pet_dir / "vet-note.txt"
            document_path.write_bytes(original)
            cursor = FakeCursor(rows=[(document_id, user_id, document_path.name, "pets")])

            with patch("intake.get_db_connection", return_value=FakeConnection(cursor)):
                migrated = encrypt_existing_documents(upload_dir, self.key)

            encrypted = document_path.read_bytes()
            self.assertEqual(migrated, 1)
            self.assertEqual(self.cipher.decrypt(encrypted), original)
            self.assertIn("UPDATE pet_uploaded_documents", cursor.statements[1][0])

    def test_interrupted_migration_can_resume_without_double_encryption(self):
        user_id = uuid4()
        document_id = uuid4()
        original = b"resume-safe content"
        with TemporaryDirectory() as upload_dir:
            user_dir = Path(upload_dir) / str(user_id)
            user_dir.mkdir()
            document_path = user_dir / "document.txt"
            document_path.write_bytes(original)
            row = (document_id, user_id, document_path.name, "people")
            failing_cursor = FakeCursor(rows=[row], fail_update=True)

            with patch("intake.get_db_connection", return_value=FakeConnection(failing_cursor)):
                with self.assertRaises(RuntimeError):
                    encrypt_existing_documents(upload_dir, self.key)

            first_encrypted_value = document_path.read_bytes()
            self.assertEqual(self.cipher.decrypt(first_encrypted_value), original)
            cursor = FakeCursor(rows=[row])
            with patch("intake.get_db_connection", return_value=FakeConnection(cursor)):
                migrated = encrypt_existing_documents(upload_dir, self.key)

            self.assertEqual(migrated, 1)
            self.assertEqual(document_path.read_bytes(), first_encrypted_value)
            self.assertEqual(self.cipher.decrypt(document_path.read_bytes()), original)

    def test_on_demand_read_decrypts_in_memory_without_changing_disk(self):
        user_id = uuid4()
        document_id = uuid4()
        original = b"read only in memory"
        encrypted = self.cipher.encrypt(original)
        with TemporaryDirectory() as upload_dir:
            user_dir = Path(upload_dir) / str(user_id)
            user_dir.mkdir()
            document_path = user_dir / "stored.txt"
            document_path.write_bytes(encrypted)
            cursor = FakeCursor(row=("patient-note.txt", document_path.name, "text/plain", True))

            with patch("intake.get_db_connection", return_value=FakeConnection(cursor)):
                document = get_user_document(user_id, document_id, upload_dir, self.key)

            self.assertEqual(document["content"], original)
            self.assertEqual(document_path.read_bytes(), encrypted)

    def test_delete_user_documents_removes_only_the_users_files(self):
        user_id = uuid4()
        stored_names = ["first.txt", "second.txt", "../other-user.txt"]
        cursor = FakeCursor(rows=[(stored_name,) for stored_name in stored_names])
        with TemporaryDirectory() as upload_dir:
            user_dir = Path(upload_dir) / str(user_id)
            user_dir.mkdir()
            for stored_name in stored_names[:2]:
                (user_dir / stored_name).write_text("private")
            other_user_file = Path(upload_dir) / "other-user.txt"
            other_user_file.write_text("keep")

            with patch("intake.get_db_connection", return_value=FakeConnection(cursor)):
                deleted = delete_user_documents(user_id, upload_dir)

            self.assertEqual(deleted, len(stored_names))
            self.assertFalse((user_dir / "first.txt").exists())
            self.assertFalse((user_dir / "second.txt").exists())
            self.assertTrue(other_user_file.exists())
            self.assertEqual(
                [params for _query, params in cursor.statements],
                [(user_id,)],
            )
            self.assertIn("RETURNING stored_name", cursor.statements[0][0])

    def test_pet_bulk_delete_leaves_people_files_untouched(self):
        user_id = uuid4()
        cursor = FakeCursor(rows=[("pet-note.txt",)])
        with TemporaryDirectory() as upload_dir:
            people_dir = Path(upload_dir) / str(user_id)
            pet_dir = people_dir / "pets"
            pet_dir.mkdir(parents=True)
            (people_dir / "health-note.txt").write_text("people file")
            (pet_dir / "pet-note.txt").write_text("pet file")

            with patch("intake.get_db_connection", return_value=FakeConnection(cursor)):
                deleted = delete_user_documents(user_id, upload_dir, "pets")

            self.assertEqual(deleted, 1)
            self.assertTrue((people_dir / "health-note.txt").exists())
            self.assertFalse((pet_dir / "pet-note.txt").exists())
            self.assertIn("DELETE FROM pet_uploaded_documents", cursor.statements[0][0])

    def test_new_upload_is_encrypted_before_it_is_written(self):
        user_id = uuid4()
        original = b"new patient upload"
        cursor = FakeCursor()
        with TemporaryDirectory() as upload_dir:
            with (
                patch("intake.scan_with_clamav", return_value=True),
                patch("intake.get_db_connection", return_value=FakeConnection(cursor)),
            ):
                result = store_documents(
                    [("note.txt", original)],
                    user_id,
                    upload_dir,
                    "clamav",
                    3310,
                    True,
                    self.key,
                )

            stored_name = f"{result['uploaded'][0]['id']}.txt"
            stored_path = Path(upload_dir) / str(user_id) / stored_name
            encrypted = stored_path.read_bytes()
            self.assertNotEqual(encrypted, original)
            self.assertEqual(self.cipher.decrypt(encrypted), original)
            self.assertEqual(stat.S_IMODE(stored_path.stat().st_mode), 0o600)

    def test_pet_upload_uses_separate_directory_and_workspace(self):
        user_id = uuid4()
        cursor = FakeCursor()
        with TemporaryDirectory() as upload_dir:
            with (
                patch("intake.scan_with_clamav", return_value=True),
                patch("intake.get_db_connection", return_value=FakeConnection(cursor)),
            ):
                result = store_documents(
                    [("vet-note.txt", b"pet care details")],
                    user_id,
                    upload_dir,
                    "clamav",
                    3310,
                    False,
                    "",
                    "pets",
                )

            stored_name = f"{result['uploaded'][0]['id']}.txt"
            self.assertTrue((Path(upload_dir) / str(user_id) / "pets" / stored_name).exists())
            insert_query, _insert_params = next(
                (query, params)
                for query, params in cursor.statements
                if "INSERT INTO pet_uploaded_documents" in query
            )
            self.assertIn("INSERT INTO pet_uploaded_documents", insert_query)


if __name__ == "__main__":
    unittest.main()