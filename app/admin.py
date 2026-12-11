from __future__ import annotations

import shutil
from pathlib import Path
from uuid import UUID

from database import get_db_connection
from workspaces import user_upload_directory


def list_users() -> list[dict]:
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT users.id, users.username, users.display_name, users.role, users.created_at,
                    (SELECT COUNT(*) FROM chat_sessions WHERE user_id = users.id)
                        + (SELECT COUNT(*) FROM pet_chat_sessions WHERE user_id = users.id),
                    (SELECT COUNT(*) FROM uploaded_documents WHERE user_id = users.id)
                        + (SELECT COUNT(*) FROM pet_uploaded_documents WHERE user_id = users.id),
                    (SELECT COALESCE(SUM(size_bytes), 0) FROM uploaded_documents WHERE user_id = users.id)
                        + (SELECT COALESCE(SUM(size_bytes), 0) FROM pet_uploaded_documents WHERE user_id = users.id),
                    (SELECT COUNT(*) FROM chat_messages AS messages
                     JOIN chat_sessions AS sessions ON sessions.id = messages.session_id
                     WHERE sessions.user_id = users.id AND messages.feedback = 'up')
                        + (SELECT COUNT(*) FROM pet_chat_messages AS messages
                           JOIN pet_chat_sessions AS sessions ON sessions.id = messages.session_id
                           WHERE sessions.user_id = users.id AND messages.feedback = 'up'),
                    (SELECT COUNT(*) FROM chat_messages AS messages
                     JOIN chat_sessions AS sessions ON sessions.id = messages.session_id
                     WHERE sessions.user_id = users.id AND messages.feedback = 'down')
                        + (SELECT COUNT(*) FROM pet_chat_messages AS messages
                           JOIN pet_chat_sessions AS sessions ON sessions.id = messages.session_id
                           WHERE sessions.user_id = users.id AND messages.feedback = 'down')
                FROM app_users AS users
                WHERE users.password_hash IS NOT NULL AND users.is_placeholder = FALSE
                ORDER BY users.created_at DESC
                """
            )
            rows = cursor.fetchall()
    return [
        {
            "id": str(row[0]),
            "username": row[1],
            "display_name": row[2],
            "role": row[3],
            "created_at": row[4],
            "chat_count": row[5],
            "file_count": row[6],
            "storage_bytes": row[7],
            "thumbs_up_count": row[8],
            "thumbs_down_count": row[9],
        }
        for row in rows
    ]


def get_user_detail(user_id: UUID) -> dict | None:
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, username, display_name, role, created_at
                FROM app_users
                WHERE id = %s AND password_hash IS NOT NULL AND is_placeholder = FALSE
                """,
                (user_id,),
            )
            user = cursor.fetchone()
            if user is None:
                return None

            cursor.execute(
                """
                SELECT id, title, model_name, created_at, updated_at, status, 'people' AS workspace,
                    (SELECT COUNT(*) FROM chat_messages WHERE session_id = chat_sessions.id),
                    (SELECT COUNT(*) FROM chat_messages
                     WHERE session_id = chat_sessions.id AND feedback = 'up'),
                    (SELECT COUNT(*) FROM chat_messages
                     WHERE session_id = chat_sessions.id AND feedback = 'down')
                FROM chat_sessions
                WHERE user_id = %s
                UNION ALL
                SELECT id, title, model_name, created_at, updated_at, status, 'pets' AS workspace,
                    (SELECT COUNT(*) FROM pet_chat_messages WHERE session_id = pet_chat_sessions.id),
                    (SELECT COUNT(*) FROM pet_chat_messages
                     WHERE session_id = pet_chat_sessions.id AND feedback = 'up'),
                    (SELECT COUNT(*) FROM pet_chat_messages
                     WHERE session_id = pet_chat_sessions.id AND feedback = 'down')
                FROM pet_chat_sessions
                WHERE user_id = %s
                ORDER BY updated_at DESC
                """,
                (user_id, user_id),
            )
            sessions = [
                {
                    "id": str(row[0]),
                    "title": row[1] or "New conversation",
                    "model_name": row[2],
                    "created_at": row[3],
                    "updated_at": row[4],
                    "status": row[5],
                    "workspace": row[6],
                    "message_count": row[7],
                    "thumbs_up_count": row[8],
                    "thumbs_down_count": row[9],
                }
                for row in cursor.fetchall()
            ]
            cursor.execute(
                """
                SELECT id, original_name, mime_type, size_bytes, is_encrypted, created_at, 'people' AS workspace
                FROM uploaded_documents
                WHERE user_id = %s
                UNION ALL
                SELECT id, original_name, mime_type, size_bytes, is_encrypted, created_at, 'pets' AS workspace
                FROM pet_uploaded_documents
                WHERE user_id = %s
                ORDER BY created_at DESC
                """,
                (user_id, user_id),
            )
            documents = [
                {
                    "id": str(row[0]),
                    "filename": row[1],
                    "mime_type": row[2],
                    "size_bytes": row[3],
                    "is_encrypted": row[4],
                    "created_at": row[5],
                    "workspace": row[6],
                }
                for row in cursor.fetchall()
            ]

    return {
        "user": {
            "id": str(user[0]),
            "username": user[1],
            "display_name": user[2],
            "role": user[3],
            "created_at": user[4],
        },
        "sessions": sessions,
        "documents": documents,
        "storage_bytes": sum(document["size_bytes"] for document in documents),
    }


def get_chat_session(session_id: UUID) -> dict | None:
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT title, model_name, created_at, updated_at, status, 'people' AS workspace
                FROM chat_sessions
                WHERE id = %s
                """,
                (session_id,),
            )
            session = cursor.fetchone()
            messages_table = "chat_messages"
            if session is None:
                cursor.execute(
                    """
                    SELECT title, model_name, created_at, updated_at, status, 'pets' AS workspace
                    FROM pet_chat_sessions
                    WHERE id = %s
                    """,
                    (session_id,),
                )
                session = cursor.fetchone()
                messages_table = "pet_chat_messages"
            if session is None:
                return None
            cursor.execute(
                f"""
                SELECT role, content, created_at, feedback
                FROM {messages_table}
                WHERE session_id = %s
                ORDER BY id
                """,
                (session_id,),
            )
            messages = [
                {"role": row[0], "content": row[1], "created_at": row[2], "feedback": row[3]}
                for row in cursor.fetchall()
            ]
    return {
        "id": str(session_id),
        "title": session[0] or "New conversation",
        "model_name": session[1],
        "created_at": session[2],
        "updated_at": session[3],
        "status": session[4],
        "workspace": session[5],
        "messages": messages,
    }


def delete_chat_session(session_id: UUID) -> bool:
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("DELETE FROM chat_sessions WHERE id = %s RETURNING id", (session_id,))
            if cursor.fetchone() is not None:
                return True
            cursor.execute("DELETE FROM pet_chat_sessions WHERE id = %s RETURNING id", (session_id,))
            return cursor.fetchone() is not None


def delete_document(document_id: UUID, upload_dir: str) -> bool:
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                "DELETE FROM uploaded_documents WHERE id = %s RETURNING user_id, stored_name",
                (document_id,),
            )
            row = cursor.fetchone()
            workspace = "people"
            if row is None:
                cursor.execute(
                    "DELETE FROM pet_uploaded_documents WHERE id = %s RETURNING user_id, stored_name",
                    (document_id,),
                )
                row = cursor.fetchone()
                workspace = "pets"
    if row is None:
        return False

    user_id, stored_name = row
    if Path(stored_name).name == stored_name:
        (user_upload_directory(upload_dir, user_id, workspace) / stored_name).unlink(missing_ok=True)
    return True


def delete_user(user_id: UUID, upload_dir: str) -> bool:
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT id FROM app_users
                WHERE id = %s AND password_hash IS NOT NULL AND is_placeholder = FALSE
                """,
                (user_id,),
            )
            if cursor.fetchone() is None:
                return False
            cursor.execute("DELETE FROM uploaded_documents WHERE user_id = %s", (user_id,))
            cursor.execute("DELETE FROM pet_uploaded_documents WHERE user_id = %s", (user_id,))
            cursor.execute(
                """
                DELETE FROM app_users
                WHERE id = %s AND password_hash IS NOT NULL AND is_placeholder = FALSE
                RETURNING id
                """,
                (user_id,),
            )
            deleted = cursor.fetchone()
    if deleted is None:
        return False

    user_directory = Path(upload_dir) / str(user_id)
    if user_directory.exists():
        shutil.rmtree(user_directory)
    return True