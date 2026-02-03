from pydantic import BaseModel
from typing import List, Optional


class PublicPlanResponse(BaseModel):
    id: int
    name: str
    price: float
    duration_months: int
    description: Optional[str] = None
    features: List[str] = []
    max_words_per_check: int
    monthly_checks: int
    can_export_pdf: bool

