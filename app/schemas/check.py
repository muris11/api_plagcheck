from pydantic import BaseModel, Field
from typing import Optional, List
from enum import Enum
from datetime import datetime


class InputType(str, Enum):
    TEXT = "text"
    PDF = "pdf"
    DOCX = "docx"
    TXT = "txt"


class CheckStatus(str, Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    DONE = "done"
    FAILED = "failed"


class PaywallReason(str, Enum):
    WORD_LIMIT = "word_limit"
    DAILY_LIMIT = "daily_limit"


# Request Schemas
class CheckRequest(BaseModel):
    """Request for AI content check."""
    text: Optional[str] = Field(None, description="Text to check (if not uploading file)")
    
    class Config:
        json_schema_extra = {
            "example": {
                "text": "Lorem ipsum dolor sit amet, consectetur adipiscing elit..."
            }
        }


# Response Schemas
class CheckCreateResponse(BaseModel):
    """Response when check is created successfully."""
    check_id: str
    status: CheckStatus
    word_count: int
    estimated_time_seconds: int = Field(default=15)


class PaywallResponse(BaseModel):
    """Response when paywall is triggered."""
    paywall_required: bool = True
    reason: PaywallReason
    message: str
    word_count: Optional[int] = None
    remaining_checks: Optional[int] = None


# Removed: SegmentMatchSchema and SourceSchema (plagiarism feature removed)


class AIHighlightSchema(BaseModel):
    """AI-indicated text segment (sentence-level)."""
    start: int = Field(description="Start character offset (inclusive)")
    end: int = Field(description="End character offset (exclusive)")
    score: float = Field(ge=0, le=100)


class AISentenceSchema(BaseModel):
    """Sentence-level AI score for display."""
    text: str
    score: float = Field(ge=0, le=100)
    is_ai: bool


class CheckResultResponse(BaseModel):
    """Full check result response."""
    check_id: str
    status: CheckStatus
    word_count: int
    text: Optional[str] = None  # Original input text for highlighting
    progress_percent: Optional[int] = None
    ai_score: Optional[float] = None
    ai_confidence: Optional[str] = None  # low, medium, high
    ai_method: Optional[str] = None
    ai_highlights: List[AIHighlightSchema] = []
    ai_sentences: List[AISentenceSchema] = []
    created_at: datetime
    finished_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class CheckListItem(BaseModel):
    """Summary item for history list."""
    check_id: str
    word_count: int
    status: CheckStatus
    ai_score: Optional[float] = None
    created_at: datetime


class CheckHistoryResponse(BaseModel):
    """Paginated check history."""
    items: List[CheckListItem]
    total: int
    page: int
    page_size: int
