from pathlib import Path
from typing import Annotated, Literal, Optional

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.schemas.common import UTCDatetime


def _existing_folder(value: str) -> str:
    path = Path(value.strip()).expanduser()
    if not path.is_absolute():
        raise ValueError("Enter the full path to the folder")
    if not path.is_dir():
        raise ValueError("No folder exists at this path")
    return str(path.resolve())


FolderPath = Annotated[str, AfterValidator(_existing_folder)]
Name = Annotated[str, Field(min_length=1, max_length=255)]


class ProjectCreate(BaseModel):
    name: Name
    # Only folders on the machine running the API can be scanned so far.
    source_type: Literal["local"] = "local"
    repository_path: FolderPath


class ProjectUpdate(BaseModel):
    name: Optional[Name] = None
    repository_path: Optional[FolderPath] = None


class ProjectResponse(BaseModel):
    id: int
    name: str
    source_type: str
    repository_path: str
    created_at: UTCDatetime
    model_config = ConfigDict(from_attributes=True)
