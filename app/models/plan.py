from sqlalchemy import Column, BigInteger, String, Integer, Boolean, DECIMAL, TIMESTAMP, func
from sqlalchemy.orm import relationship
from app.database import Base


class Plan(Base):
    """
    plans table - Subscription plans (Free, Basic, Pro).
    
    Relationships:
    - 1:N with subscriptions
    """
    __tablename__ = "plans"
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    name = Column(String(50), unique=True, nullable=False)
    max_words_per_check = Column(Integer, nullable=False, default=1000)
    monthly_checks = Column(Integer, nullable=False, default=5)
    can_export_pdf = Column(Boolean, default=False, nullable=False)
    price = Column(DECIMAL(12, 2), default=0, nullable=False)
    
    # New fields for tier system
    duration_months = Column(Integer, nullable=False, default=1)
    description = Column(String(255), nullable=True)
    features = Column(String(1000), nullable=True)  # JSON string
    is_active = Column(Boolean, default=True, nullable=False)
    sort_order = Column(Integer, default=0, nullable=False)
    
    created_at = Column(TIMESTAMP, server_default=func.now(), nullable=False)
    
    # Relationships
    subscriptions = relationship("Subscription", back_populates="plan", lazy="dynamic")
    
    def __repr__(self):
        return f"<Plan(id={self.id}, name='{self.name}', max_words={self.max_words_per_check})>"
