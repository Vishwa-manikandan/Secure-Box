"""Rule catalog endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.scanners.rules import rule_catalog
from app.schemas import RuleCatalog, RuleOut

router = APIRouter(tags=["rules"])


@router.get("/rules", response_model=RuleCatalog, dependencies=[Depends(get_current_user)])
def list_rules() -> RuleCatalog:
    rules = [RuleOut.model_validate(entry) for entry in rule_catalog()]
    return RuleCatalog(total=len(rules), rules=rules)
