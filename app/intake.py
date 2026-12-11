from __future__ import annotations

import mimetypes
import os
import socket
import struct
import tempfile
import zipfile
from io import BytesIO
from pathlib import Path, PurePosixPath
from uuid import UUID, uuid4

from cryptography.fernet import Fernet, InvalidToken

from database import get_db_connection
from workspaces import Workspace, user_upload_directory

MAX_UPLOAD_SIZE = 100 * 1024 * 1024
MAX_FILE_COUNT = 100
MAX_ARCHIVE_ITEMS = 100
ALLOWED_EXTENSIONS = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".jpg", ".png", ".tif", ".txt", ".rtf"}
TEXT_EXTENSIONS = {".md", ".markdown", ".csv", ".tsv", ".log", ".json", ".xml", ".yaml", ".yml"}


class ScannerUnavailableError(Exception):
    pass


def _documents_table(workspace: Workspace) -> str:
    if workspace == "people":
        return "uploaded_documents"
    if workspace == "pets":
        return "pet_uploaded_documents"
    raise ValueError("Invalid workspace")


def _file_cipher(key: str) -> Fernet:
    if not key:
        raise ValueError("FILE_ENCRYPTION_KEY is required when file encryption is enabled")
    try:
        return Fernet(key.encode("ascii"))
    except (TypeError, ValueError) as exc:
        raise ValueError(
            "FILE_ENCRYPTION_KEY must be a URL-safe base64 Fernet key generated from 32 random bytes"
        ) from exc


def encrypt_existing_documents(upload_dir: str, encryption_key: str) -> int:
    cipher = _file_cipher(encryption_key)
    migrated = 0

    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, user_id, stored_name, 'people' AS workspace
                FROM uploaded_documents WHERE is_encrypted = FALSE
                UNION ALL
                SELECT id, user_id, stored_name, 'pets' AS workspace
                FROM pet_uploaded_documents WHERE is_encrypted = FALSE
                """
            )
            documents = cursor.fetchall()

            for document_id, user_id, stored_name, workspace in documents:
                if Path(stored_name).name != stored_name:
                    raise ValueError("Invalid stored document name")
                path = user_upload_directory(upload_dir, user_id, workspace) / stored_name
                content = path.read_bytes()
                try:
                    cipher.decrypt(content)
                    encrypted_content = content
                except InvalidToken as exc:
                    if content.startswith(b"gAAAA"):
                        raise ValueError("The configured encryption key cannot migrate an encrypted document") from exc
                    encrypted_content = cipher.encrypt(content)

                if encrypted_content != content:
                    temporary_path = None
                    try:
                        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".pachat-encrypt-", delete=False) as temporary:
                            temporary_path = Path(temporary.name)
                            os.chmod(temporary_path, 0o600)
                            temporary.write(encrypted_content)
                            temporary.flush()
                            os.fsync(temporary.fileno())
                        os.replace(temporary_path, path)
                    finally:
                        if temporary_path is not None:
                            temporary_path.unlink(missing_ok=True)

                documents_table = _documents_table(workspace)
                cursor.execute(
                    f"UPDATE {documents_table} SET is_encrypted = TRUE WHERE id = %s AND user_id = %s",
                    (document_id, user_id),
                )
                migrated += 1

    return migrated


def is_acceptable_document(filename: str, content: bytes | None = None) -> bool:
    suffix = Path(filename).suffix.lower()
    if suffix in ALLOWED_EXTENSIONS or suffix in TEXT_EXTENSIONS:
        return True
    mime_type, _ = mimetypes.guess_type(filename)
    if mime_type and (mime_type.startswith("text/") or mime_type.startswith("image/")):
        return True
    if mime_type or content is None or b"\0" in content:
        return False
    try:
        content.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False


def scan_with_clamav(content: bytes, host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=10) as scanner:
            scanner.settimeout(30)
            scanner.sendall(b"zINSTREAM\0")
            for offset in range(0, len(content), 1024 * 1024):
                chunk = content[offset : offset + 1024 * 1024]
                scanner.sendall(struct.pack("!I", len(chunk)) + chunk)
            scanner.sendall(struct.pack("!I", 0))
            response = bytearray()
            while not response.endswith(b"\0"):
                part = scanner.recv(4096)
                if not part:
                    raise OSError("ClamAV closed the connection without a result")
                response.extend(part)
                if len(response) > 4096:
                    raise OSError("ClamAV returned an oversized response")
    except OSError as exc:
        raise ScannerUnavailableError("ClamAV could not scan the upload") from exc

    result = response.rstrip(b"\0").decode("utf-8", errors="replace")
    if result.endswith(": OK"):
        return True
    if result.endswith(" FOUND"):
        return False
    raise ScannerUnavailableError(f"Unexpected ClamAV response: {result}")


def decrypt_document(content: bytes, key: str) -> bytes:
    try:
        return _file_cipher(key).decrypt(content)
    except (TypeError, ValueError, InvalidToken) as exc:
        raise ValueError("The configured encryption key cannot decrypt this document") from exc


def _document_entries(payloads: list[tuple[str, bytes]]) -> tuple[list[tuple[str, bytes]], list[dict[str, str]]]:
    documents = []
    rejected = []
    extracted_total = 0

    for filename, content in payloads:
        if Path(filename).name.startswith("._"):
            continue
        if Path(filename).suffix.lower() != ".zip":
            if is_acceptable_document(filename, content):
                documents.append((Path(filename).name, content))
            else:
                rejected.append({"filename": filename, "reason": "Unsupported file type"})
            continue

        try:
            with zipfile.ZipFile(BytesIO(content)) as archive:
                items = [
                    item
                    for item in archive.infolist()
                    if not item.is_dir() and not PurePosixPath(item.filename).name.startswith("._")
                ]
                if len(items) > MAX_ARCHIVE_ITEMS:
                    raise ValueError("ZIP archive contains too many files")
                for item in items:
                    name = PurePosixPath(item.filename).name
                    if not name or item.file_size > MAX_UPLOAD_SIZE:
                        rejected.append({"filename": item.filename, "reason": "File exceeds the upload size limit"})
                        continue
                    if item.external_attr >> 16 & 0o170000 == 0o120000:
                        rejected.append({"filename": item.filename, "reason": "Links are not accepted"})
                        continue
                    mime_type, _ = mimetypes.guess_type(name)
                    if not is_acceptable_document(name) and mime_type:
                        rejected.append({"filename": item.filename, "reason": "Unsupported file type"})
                        continue
                    extracted_total += item.file_size
                    if extracted_total > MAX_UPLOAD_SIZE:
                        raise ValueError("ZIP contents exceed the 100 MB upload limit")
                    with archive.open(item) as extracted:
                        document = extracted.read(MAX_UPLOAD_SIZE + 1)
                    if len(document) != item.file_size:
                        raise ValueError("ZIP entry size does not match its metadata")
                    if not is_acceptable_document(name, document):
                        rejected.append({"filename": item.filename, "reason": "Unsupported file type"})
                        continue
                    documents.append((name, document))
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError, OSError) as exc:
            raise ValueError(f"{filename}: invalid or unreadable ZIP archive") from exc

    return documents, rejected


def store_documents(
    payloads: list[tuple[str, bytes]],
    user_id: UUID,
    upload_dir: str,
    scanner_host: str,
    scanner_port: int,
    encryption_enabled: bool,
    encryption_key: str,
    workspace: Workspace = "people",
) -> dict:
    cipher = None
    if encryption_enabled:
        cipher = _file_cipher(encryption_key)

    documents, rejected = _document_entries(payloads)
    scanned = []
    for filename, content in documents:
        if scan_with_clamav(content, scanner_host, scanner_port):
            scanned.append((filename, content))
        else:
            rejected.append({"filename": filename, "reason": "Virus detected; file deleted"})

    if not scanned:
        return {"uploaded": [], "rejected": rejected}

    stored = []
    documents_table = _documents_table(workspace)
    user_dir = user_upload_directory(upload_dir, user_id, workspace)
    user_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(user_dir, 0o700)
    created_paths = []
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cursor:
                for filename, content in scanned:
                    document_id = uuid4()
                    stored_name = f"{document_id}{Path(filename).suffix.lower()}"
                    stored_content = cipher.encrypt(content) if cipher else content
                    destination = user_dir / stored_name
                    descriptor = destination.open("xb")
                    created_paths.append(destination)
                    try:
                        os.chmod(destination, 0o600)
                        with descriptor:
                            descriptor.write(stored_content)
                    except Exception:
                        descriptor.close()
                        raise

                    mime_type = mimetypes.guess_type(filename)[0] or (
                        "text/plain" if Path(filename).suffix.lower() in TEXT_EXTENSIONS else "application/octet-stream"
                    )
                    cursor.execute(
                        f"""
                        INSERT INTO {documents_table}
                            (id, user_id, original_name, stored_name, mime_type, size_bytes, is_encrypted)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            document_id,
                            user_id,
                            filename,
                            stored_name,
                            mime_type,
                            len(content),
                            encryption_enabled,
                        ),
                    )
                    stored.append({"id": str(document_id), "filename": filename, "size_bytes": len(content)})
    except Exception:
        for path in created_paths:
            path.unlink(missing_ok=True)
        raise

    return {"uploaded": stored, "rejected": rejected}


def list_user_documents(user_id: UUID, workspace: Workspace = "people") -> list[dict]:
    documents_table = _documents_table(workspace)
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT id, original_name, mime_type, size_bytes, created_at
                FROM {documents_table}
                WHERE user_id = %s ORDER BY created_at DESC
                """,
                (user_id,),
            )
            rows = cursor.fetchall()
    return [
        {"id": str(row[0]), "filename": row[1], "mime_type": row[2], "size_bytes": row[3], "created_at": row[4]}
        for row in rows
    ]


def get_user_document(
    user_id: UUID,
    document_id: UUID,
    upload_dir: str,
    encryption_key: str,
    workspace: Workspace = "people",
) -> dict | None:
    documents_table = _documents_table(workspace)
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT original_name, stored_name, mime_type, is_encrypted
                FROM {documents_table}
                WHERE id = %s AND user_id = %s
                """,
                (document_id, user_id),
            )
            row = cursor.fetchone()
    if row is None:
        return None

    filename, stored_name, mime_type, is_encrypted = row
    if Path(stored_name).name != stored_name:
        raise ValueError("Invalid stored document name")
    content = (user_upload_directory(upload_dir, user_id, workspace) / stored_name).read_bytes()
    if is_encrypted:
        content = decrypt_document(content, encryption_key)
    return {"filename": filename, "mime_type": mime_type, "content": content}


def delete_user_document(
    user_id: UUID,
    document_id: UUID,
    upload_dir: str,
    workspace: Workspace = "people",
) -> bool:
    documents_table = _documents_table(workspace)
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                f"SELECT stored_name FROM {documents_table} WHERE id = %s AND user_id = %s",
                (document_id, user_id),
            )
            row = cursor.fetchone()
            if row is None:
                return False
            stored_name = row[0]
            cursor.execute(
                f"DELETE FROM {documents_table} WHERE id = %s AND user_id = %s",
                (document_id, user_id),
            )
    if Path(stored_name).name == stored_name:
        (user_upload_directory(upload_dir, user_id, workspace) / stored_name).unlink(missing_ok=True)
    return True


def delete_user_documents(user_id: UUID, upload_dir: str, workspace: Workspace = "people") -> int:
    documents_table = _documents_table(workspace)
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                f"DELETE FROM {documents_table} WHERE user_id = %s RETURNING stored_name",
                (user_id,),
            )
            stored_names = [row[0] for row in cursor.fetchall()]

    user_dir = user_upload_directory(upload_dir, user_id, workspace)
    for stored_name in stored_names:
        if Path(stored_name).name == stored_name:
            (user_dir / stored_name).unlink(missing_ok=True)
    return len(stored_names)
