from pathlib import Path
from typing import Literal
from uuid import UUID

Workspace = Literal["people", "pets"]


def workspace_from_path(path: str) -> Workspace:
    return "pets" if path.startswith("/api/pet/") else "people"


def user_upload_directory(upload_dir: str, user_id: UUID, workspace: Workspace) -> Path:
    directory = Path(upload_dir) / str(user_id)
    if workspace == "pets":
        return directory / "pets"
    if workspace != "people":
        raise ValueError("Invalid workspace")
    return directory
