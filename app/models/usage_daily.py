from sqlalchemy import Column, BigInteger, Enum, Date, Integer, Index
from sqlalchemy.dialects.mysql import BINARY
from app.database import Base
import enum


class SubjectType(str, enum.Enum):
    """Subject type for polymorphic relationship."""
    USER = "user"
    ANONYMOUS = "anonymous"


class UsageDaily(Base):
    """
    usage_daily table - Daily usage tracking for rate limiting.
    
    Tracks both registered users and anonymous sessions.
    Used to enforce daily check limits.
    """
    __tablename__ = "usage_daily"
    __table_args__ = (
        Index('ix_usage_subject_date', 'subject_type', 'usage_date'),
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    subject_type = Column(Enum(SubjectType), nullable=False)
    subject_id = Column(BINARY(16), nullable=False)
    usage_date = Column(Date, nullable=False)
    checks_used = Column(Integer, default=0, nullable=False)
    words_used = Column(Integer, default=0, nullable=False)
    
    def increment_usage(self, word_count: int):
        """Increment daily usage counters."""
        self.checks_used += 1
        self.words_used += word_count
    
    def __repr__(self):
        return f"<UsageDaily(id={self.id}, type='{self.subject_type}', date={self.usage_date}, checks={self.checks_used})>"
