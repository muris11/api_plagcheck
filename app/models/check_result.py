from sqlalchemy import Column, BigInteger, String, DECIMAL, ForeignKey, JSON
from sqlalchemy.dialects.mysql import BINARY
from sqlalchemy.orm import relationship
from app.database import Base


class CheckResult(Base):
    """
    check_results table - Results of plagiarism check.
    
    Stores overall scores and report file paths.
    One-to-one relationship with checks.
    
    Relationships:
    - 1:1 with checks
    """
    __tablename__ = "check_results"
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    check_id = Column(BINARY(16), ForeignKey("checks.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    plagiarism_score = Column(DECIMAL(5, 2), nullable=False, default=0)
    ai_score = Column(DECIMAL(5, 2), nullable=False, default=0)
    ai_confidence = Column(String(20), nullable=True)
    ai_method = Column(String(50), nullable=True)
    ai_highlights = Column(JSON, nullable=True)
    ai_sentences = Column(JSON, nullable=True)
    report_html_path = Column(String(500), nullable=True)
    report_pdf_path = Column(String(500), nullable=True)
    
    # Relationships
    check = relationship("Check", back_populates="result")
    
    def __repr__(self):
        return f"<CheckResult(id={self.id}, plag={self.plagiarism_score}%, ai={self.ai_score}%)>"
