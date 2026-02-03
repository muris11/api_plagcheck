from sqlalchemy import Column, BigInteger, Enum, DateTime, String, ForeignKey, TIMESTAMP, func
from sqlalchemy.orm import relationship
from app.database import Base
import enum


class PaymentStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class PaymentProof(Base):
    """Payment proof upload for manual verification."""
    __tablename__ = "payment_proofs"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    plan_id = Column(BigInteger, ForeignKey("plans.id", ondelete="RESTRICT"), nullable=False, index=True)
    amount = Column(BigInteger, nullable=False)
    method = Column(String(50), nullable=False)  # gopay, dana, qris
    proof_path = Column(String(500), nullable=False)
    status = Column(Enum(PaymentStatus), default=PaymentStatus.PENDING, nullable=False)
    note = Column(String(255), nullable=True)
    created_at = Column(TIMESTAMP, server_default=func.now(), nullable=False)
    reviewed_at = Column(DateTime, nullable=True)

    user = relationship("User")
    plan = relationship("Plan")
