from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.integrations.github.client import parse_repository
from app.schemas.common import UTCDatetime


def _existing_folder(value: str) -> str:
    path = Path(value.strip()).expanduser()
    if not path.is_absolute():
        raise ValueError("Enter the full path to the folder")
    if not path.is_dir():
        raise ValueError("No folder exists at this path")
    return str(path.resolve())


Name = Annotated[str, Field(min_length=1, max_length=255)]


class ProjectCreate(BaseModel):
    source_type: Literal["local", "github"] = "local"
    # A folder on the machine running the API, or a GitHub repository.
    repository_path: str
    # Defaults to the name of the folder or repository.
    name: Name = ""

    @model_validator(mode="after")
    def _normalize(self) -> "ProjectCreate":
        if self.source_type == "github":
            self.repository_path = parse_repository(self.repository_path)
        else:
            self.repository_path = _existing_folder(self.repository_path)
        self.name = self.name or Path(self.repository_path).name or self.repository_path
        return self


class ProjectUpdate(BaseModel):
    name: Name


class ProjectResponse(BaseModel):
    id: int
    name: str
    source_type: str
    repository_path: str
    created_at: UTCDatetime
    model_config = ConfigDict(from_attributes=True)
