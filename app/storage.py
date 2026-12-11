from __future__ import annotations

from typing import Literal
from uuid import UUID, uuid4

from database import get_db_connection
from workspaces import Workspace


class SessionNotFoundError(Exception):
    pass


class DocumentNotFoundError(Exception):
    pass


def _storage_tables(workspace: Workspace) -> tuple[str, str, str, str]:
    if workspace == "people":
        return "chat_sessions", "chat_messages", "uploaded_documents", "chat_session_documents"
    if workspace == "pets":
        return "pet_chat_sessions", "pet_chat_messages", "pet_uploaded_documents", "pet_chat_session_documents"
    raise ValueError("Invalid workspace")


def prepare_chat(
    user_id: UUID,
    session_id: UUID | None,
    user_message: str,
    model_name: str,
    document_ids: list[UUID] | None = None,
    workspace: Workspace = "people",
) -> tuple[UUID, list[dict[str, str]]]:
    document_ids = list(dict.fromkeys(document_ids or []))
    sessions_table, messages_table, documents_table, attachments_table = _storage_tables(workspace)

    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            if session_id is None:
                session_id = uuid4()
                cursor.execute(
                    f"""
                    INSERT INTO {sessions_table} (id, user_id, title, model_name)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (session_id, user_id, user_message[:80], model_name),
                )
                messages: list[dict[str, str]] = []
            else:
                cursor.execute(
                    f"SELECT status FROM {sessions_table} WHERE id = %s AND user_id = %s",
                    (session_id, user_id),
                )
                session = cursor.fetchone()
                if session is None or session[0] != "active":
                    raise SessionNotFoundError(str(session_id))

                cursor.execute(
                    f"""
                    SELECT role, content
                    FROM {messages_table}
                    WHERE session_id = %s
                    ORDER BY id
                    """,
                    (session_id,),
                )
                messages = [
                    {"role": role, "content": content}
                    for role, content in cursor.fetchall()
                ]

            for document_id in document_ids:
                cursor.execute(
                    f"SELECT id FROM {documents_table} WHERE id = %s AND user_id = %s",
                    (document_id, user_id),
                )
                if cursor.fetchone() is None:
                    raise DocumentNotFoundError(str(document_id))

            cursor.execute(f"DELETE FROM {attachments_table} WHERE session_id = %s", (session_id,))
            for document_id in document_ids:
                cursor.execute(
                    f"INSERT INTO {attachments_table} (session_id, document_id) VALUES (%s, %s)",
                    (session_id, document_id),
                )

            cursor.execute(
                f"""
                INSERT INTO {messages_table} (session_id, role, content, model_name)
                VALUES (%s, 'user', %s, %s)
                """,
                (session_id, user_message, model_name),
            )
            cursor.execute(
                f"UPDATE {sessions_table} SET updated_at = NOW() WHERE id = %s",
                (session_id,),
            )

    messages.append({"role": "user", "content": user_message})
    return session_id, messages


def save_assistant_message(
    user_id: UUID,
    session_id: UUID,
    content: str,
    model_name: str,
    workspace: Workspace = "people",
) -> int | None:
    sessions_table, messages_table, _documents_table, _attachments_table = _storage_tables(workspace)
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                f"""
                INSERT INTO {messages_table} (session_id, role, content, model_name)
                SELECT id, 'assistant', %s, %s FROM {sessions_table}
                WHERE id = %s AND user_id = %s
                RETURNING id
                """,
                (content, model_name, session_id, user_id),
            )
            row = cursor.fetchone()
            if row is not None:
                cursor.execute(
                    f"UPDATE {sessions_table} SET updated_at = NOW() WHERE id = %s AND user_id = %s",
                    (session_id, user_id),
                )
                return row[0]
    return None


def set_message_feedback(
    user_id: UUID,
    session_id: UUID,
    message_id: int,
    rating: Literal["up", "down"],
    workspace: Workspace = "people",
) -> bool:
    sessions_table, messages_table, _documents_table, _attachments_table = _storage_tables(workspace)
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                f"""
                UPDATE {messages_table} AS messages
                SET feedback = %s
                FROM {sessions_table} AS sessions
                WHERE messages.id = %s
                    AND messages.session_id = %s
                    AND messages.role = 'assistant'
                    AND sessions.id = messages.session_id
                    AND sessions.user_id = %s
                    AND sessions.status = 'active'
                RETURNING messages.id
                """,
                (rating, message_id, session_id, user_id),
            )
            return cursor.fetchone() is not None


def get_session(user_id: UUID, session_id: UUID, workspace: Workspace = "people") -> dict | None:
    sessions_table, messages_table, documents_table, attachments_table = _storage_tables(workspace)
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT title, model_name, created_at, updated_at
                FROM {sessions_table}
                WHERE id = %s AND user_id = %s AND status = 'active'
                """,
                (session_id, user_id),
            )
            session = cursor.fetchone()
            if session is None:
                return None

            cursor.execute(
                f"""
                SELECT id, role, content, created_at, feedback
                FROM {messages_table}
                WHERE session_id = %s
                ORDER BY id
                """,
                (session_id,),
            )
            messages = [
                {
                    "id": message_id,
                    "role": role,
                    "content": content,
                    "created_at": created_at,
                    "feedback": feedback,
                }
                for message_id, role, content, created_at, feedback in cursor.fetchall()
            ]
            cursor.execute(
                f"""
                SELECT documents.id, documents.original_name
                FROM {attachments_table} AS attachments
                JOIN {documents_table} AS documents ON documents.id = attachments.document_id
                WHERE attachments.session_id = %s AND documents.user_id = %s
                ORDER BY attachments.created_at, documents.original_name
                """,
                (session_id, user_id),
            )
            documents = [
                {"id": str(document_id), "filename": filename}
                for document_id, filename in cursor.fetchall()
            ]

    return {
        "id": session_id,
        "title": session[0],
        "model_name": session[1],
        "created_at": session[2],
        "updated_at": session[3],
        "workspace": workspace,
        "messages": messages,
        "documents": documents,
    }


def list_user_sessions(user_id: UUID, workspace: Workspace = "people") -> list[dict]:
    sessions_table, messages_table, _documents_table, _attachments_table = _storage_tables(workspace)
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT id, title, created_at, updated_at, status,
                    (SELECT COUNT(*) FROM {messages_table} WHERE session_id = {sessions_table}.id)
                FROM {sessions_table}
                WHERE user_id = %s AND status = 'active'
                ORDER BY updated_at DESC
                """,
                (user_id,),
            )
            sessions = cursor.fetchall()

    return [
        {
            "id": str(row[0]),
            "title": row[1] or "New conversation",
            "created_at": row[2],
            "updated_at": row[3],
            "status": row[4],
            "message_count": row[5],
            "workspace": workspace,
        }
        for row in sessions
    ]