from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict

from app.models.all_models import ScanStatus
from app.schemas.common import UTCDatetime


class ScanCreate(BaseModel):
    project_id: int
    scan_type: Literal["repository_full"] = "repository_full"


class ScanResponse(BaseModel):
    id: int
    project_id: int
    scan_type: str
    status: ScanStatus
    started_at: Optional[UTCDatetime]
    completed_at: Optional[UTCDatetime]
    coverage: Optional[float]
    summary: Optional[str]
    created_at: UTCDatetime
    model_config = ConfigDict(from_attributes=True)
