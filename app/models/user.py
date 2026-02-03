from sqlalchemy import Column, BigInteger, String, Enum, TIMESTAMP, func
from sqlalchemy.orm import relationship
from app.database import Base
import enum


class UserRole(str, enum.Enum):
    """User role enumeration."""
    USER = "user"
    ADMIN = "admin"


class User(Base):
    """
    users table - Premium users and administrators.
    
    Relationships:
    - 1:N with subscriptions
    - 1:N with usage_daily
    """
    __tablename__ = "users"
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    name = Column(String(100), nullable=True)
    role = Column(Enum(UserRole), default=UserRole.USER, nullable=False)
    created_at = Column(TIMESTAMP, server_default=func.now(), nullable=False)
    
    # Relationships
    subscriptions = relationship("Subscription", back_populates="user", lazy="dynamic")

    @property
    def is_active(self) -> bool:
        """Return active status for admin UI (no DB column yet)."""
        return True
    
    def get_active_subscription(self):
        """Get user's current active subscription."""
        from app.models.subscription import SubscriptionStatus
        return self.subscriptions.filter_by(status=SubscriptionStatus.ACTIVE).first()
    
    def has_premium_access(self) -> bool:
        """Check if user has active premium subscription."""
        return self.get_active_subscription() is not None
    
    def __repr__(self):
        return f"<User(id={self.id}, email='{self.email}', role='{self.role}')>"
