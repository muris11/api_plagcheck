from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class PaymentCreateResponse(BaseModel):
    id: int
    status: str


class PaymentListItem(BaseModel):
    id: int
    user_id: int
    user_email: str
    plan_id: int
    plan_name: str
    amount: int
    method: str
    status: str
    created_at: datetime
    reviewed_at: Optional[datetime] = None
    note: Optional[str] = None

