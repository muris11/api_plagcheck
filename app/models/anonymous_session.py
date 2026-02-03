from sqlalchemy import Column, LargeBinary, DateTime, TIMESTAMP, func
from sqlalchemy.dialects.mysql import BINARY
from sqlalchemy.orm import relationship
from app.database import Base
import uuid


class AnonymousSession(Base):
    """
    anonymous_sessions table - Track anonymous free users.
    
    Uses IP hash + device fingerprint to identify users without login.
    Enables rate limiting for free tier.
    
    Relationships:
    - 1:N with usage_daily
    """
    __tablename__ = "anonymous_sessions"
    
    id = Column(BINARY(16), primary_key=True, default=lambda: uuid.uuid4().bytes)
    ip_hash = Column(BINARY(64), nullable=False)
    device_hash = Column(BINARY(64), nullable=False)
    expires_at = Column(DateTime, nullable=False)
    created_at = Column(TIMESTAMP, server_default=func.now(), nullable=False)
    
    @property
    def id_hex(self) -> str:
        """Get UUID as hex string."""
        return uuid.UUID(bytes=self.id).hex
    
    def __repr__(self):
        return f"<AnonymousSession(id={self.id_hex})>"
