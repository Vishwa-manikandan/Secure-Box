from typing import Optional

from pydantic import BaseModel, ConfigDict

from app.models.all_models import FindingStatus
from app.schemas.common import UTCDatetime


class FindingResponse(BaseModel):
    id: int
    scan_id: int
    project_id: int
    rule_id: str
    category: str
    severity: str
    confidence: float
    file_path: str
    line_number: int
    description: str
    evidence_reference: Optional[str] = None
    remediation: Optional[str] = None
    status: FindingStatus
    created_at: UTCDatetime
    model_config = ConfigDict(from_attributes=True)
