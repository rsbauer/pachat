import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from auth import get_current_user
from admin import delete_document, delete_user, get_chat_session, get_user_detail, list_users
from routes import router

test_app = FastAPI()
test_app.include_router(router)


class FakeCursor:
    def __init__(self, fetchone_values=None, fetchall_values=None):
        self.fetchone_values = list(fetchone_values or [])
        self.fetchall_values = list(fetchall_values or [])
        self.statements = []

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def execute(self, query, params=None):
        self.statements.append((query, params))

    def fetchone(self):
        return self.fetchone_values.pop(0)

    def fetchall(self):
        return self.fetchall_values.pop(0)


class FakeConnection:
    def __init__(self, cursor):
        self.fake_cursor = cursor

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def cursor(self):
        return self.fake_cursor


class AdminTests(unittest.TestCase):
    def test_regular_user_cannot_access_admin_api(self):
        async def current_user():
            return {"id": uuid4(), "role": "user"}

        test_app.dependency_overrides[get_current_user] = current_user
        try:
            response = TestClient(test_app).get("/api/admin/users")
        finally:
            test_app.dependency_overrides.clear()

        self.assertEqual(response.status_code, 403)

    def test_user_listing_returns_counts_and_storage_without_file_content(self):
        user_id = uuid4()
        cursor = FakeCursor(
            fetchall_values=[[(user_id, "person", "Person", "user", None, 2, 1, 1200, 3, 1)]]
        )

        with patch("admin.get_db_connection", return_value=FakeConnection(cursor)):
            users = list_users()

        self.assertEqual(users[0]["chat_count"], 2)
        self.assertEqual(users[0]["file_count"], 1)
        self.assertEqual(users[0]["storage_bytes"], 1200)
        self.assertEqual(users[0]["thumbs_up_count"], 3)
        self.assertEqual(users[0]["thumbs_down_count"], 1)
        query = cursor.statements[0][0]
        self.assertNotIn("content", query.lower())
        self.assertNotIn("stored_name", query.lower())

    def test_user_detail_includes_user_and_chat_feedback_totals(self):
        user_id = uuid4()
        session_id = uuid4()
        cursor = FakeCursor(
            fetchone_values=[(user_id, "person", "Person", "user", None)],
            fetchall_values=[
                [(session_id, "Benefits", "model", None, None, "active", "pets", 4, 2, 1)],
                [],
            ],
        )

        with patch("admin.get_db_connection", return_value=FakeConnection(cursor)):
            detail = get_user_detail(user_id)

        self.assertEqual(detail["sessions"][0]["thumbs_up_count"], 2)
        self.assertEqual(detail["sessions"][0]["thumbs_down_count"], 1)
        self.assertEqual(detail["sessions"][0]["workspace"], "pets")

    def test_chat_transcript_includes_each_response_rating(self):
        session_id = uuid4()
        cursor = FakeCursor(
            fetchone_values=[None, ("Benefits", "model", None, None, "active", "pets")],
            fetchall_values=[[
                ("assistant", "Helpful answer", None, "up"),
                ("assistant", "Unhelpful answer", None, "down"),
                ("assistant", "Unrated answer", None, None),
            ]],
        )

        with patch("admin.get_db_connection", return_value=FakeConnection(cursor)):
            detail = get_chat_session(session_id)

        self.assertEqual(
            [message["feedback"] for message in detail["messages"]],
            ["up", "down", None],
        )
        self.assertEqual(detail["workspace"], "pets")

    def test_user_deletion_removes_document_rows_account_and_files(self):
        user_id = uuid4()
        cursor = FakeCursor(fetchone_values=[(user_id,), (user_id,)])
        with tempfile.TemporaryDirectory() as upload_dir:
            user_dir = Path(upload_dir) / str(user_id)
            user_dir.mkdir()
            (user_dir / "encrypted-file.pdf").write_bytes(b"ciphertext")
            pet_dir = user_dir / "pets"
            pet_dir.mkdir()
            (pet_dir / "vet-note.txt").write_bytes(b"pet document")

            with patch("admin.get_db_connection", return_value=FakeConnection(cursor)):
                deleted = delete_user(user_id, upload_dir)

            self.assertTrue(deleted)
            self.assertFalse(user_dir.exists())

        statements = [query for query, _params in cursor.statements]
        self.assertIn("DELETE FROM uploaded_documents WHERE user_id = %s", statements[1])
        self.assertIn("DELETE FROM pet_uploaded_documents WHERE user_id = %s", statements[2])
        self.assertIn("DELETE FROM app_users", statements[3])
        self.assertIn("RETURNING id", statements[3])

    def test_admin_document_deletion_uses_workspace_directory(self):
        user_id = uuid4()
        document_id = uuid4()
        cursor = FakeCursor(fetchone_values=[None, (user_id, "vet-note.txt")])
        with tempfile.TemporaryDirectory() as upload_dir:
            pet_dir = Path(upload_dir) / str(user_id) / "pets"
            pet_dir.mkdir(parents=True)
            (pet_dir / "vet-note.txt").write_text("pet care details")
            with patch("admin.get_db_connection", return_value=FakeConnection(cursor)):
                self.assertTrue(delete_document(document_id, upload_dir))
            self.assertFalse((pet_dir / "vet-note.txt").exists())


if __name__ == "__main__":
    unittest.main()