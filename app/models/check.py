from sqlalchemy import Column, BigInteger, String, Enum, Integer, LargeBinary, DateTime, TIMESTAMP, JSON, func
from sqlalchemy.dialects.mysql import BINARY
from sqlalchemy.orm import relationship
from app.database import Base
from app.models.usage_daily import SubjectType
import enum
import uuid


class InputType(str, enum.Enum):
    """Input document type."""
    TEXT = "text"
    PDF = "pdf"
    DOCX = "docx"
    TXT = "txt"


class CheckStatus(str, enum.Enum):
    """Check processing status."""
    QUEUED = "queued"
    PROCESSING = "processing"
    DONE = "done"
    FAILED = "failed"


class Check(Base):
    """
    checks table - Record of each plagiarism check.
    
    Stores input metadata and processing status.
    
    Relationships:
    - 1:1 with check_results
    - 1:N with check_sources
    - 1:N with segment_matches
    """
    __tablename__ = "checks"
    
    id = Column(BINARY(16), primary_key=True, default=lambda: uuid.uuid4().bytes)
    subject_type = Column(Enum(SubjectType), nullable=False)
    subject_id = Column(BINARY(16), nullable=False)
    input_type = Column(Enum(InputType), nullable=False)
    word_count = Column(Integer, nullable=False)
    status = Column(Enum(CheckStatus), default=CheckStatus.QUEUED, nullable=False, index=True)
    extracted_text_path = Column(String(500), nullable=True)
    config_snapshot = Column(JSON, nullable=True)
    created_at = Column(TIMESTAMP, server_default=func.now(), nullable=False)
    finished_at = Column(DateTime, nullable=True)
    
    # Relationships
    result = relationship("CheckResult", back_populates="check", uselist=False, cascade="all, delete-orphan")
    sources = relationship("CheckSource", back_populates="check", lazy="dynamic", cascade="all, delete-orphan")
    segment_matches = relationship("SegmentMatch", back_populates="check", lazy="dynamic", cascade="all, delete-orphan")
    
    @property
    def id_hex(self) -> str:
        """Get UUID as hex string."""
        return uuid.UUID(bytes=self.id).hex
    
    def is_complete(self) -> bool:
        """Check if processing is complete."""
        return self.status in (CheckStatus.DONE, CheckStatus.FAILED)
    
    def __repr__(self):
        return f"<Check(id={self.id_hex}, status='{self.status}', words={self.word_count})>"
