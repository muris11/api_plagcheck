from sqlalchemy import Column, BigInteger, DECIMAL, ForeignKey
from sqlalchemy.dialects.mysql import BINARY
from sqlalchemy.orm import relationship
from app.database import Base


class CheckSource(Base):
    """
    check_sources table - Similar sources found for a check.
    
    Lists corpus documents that matched the input text.
    
    Relationships:
    - N:1 with checks
    - N:1 with corpus_documents
    """
    __tablename__ = "check_sources"
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    check_id = Column(BINARY(16), ForeignKey("checks.id", ondelete="CASCADE"), nullable=False, index=True)
    source_doc_id = Column(BigInteger, ForeignKey("corpus_documents.id", ondelete="CASCADE"), nullable=False, index=True)
    score = Column(DECIMAL(5, 2), nullable=False, default=0)
    matched_percent = Column(DECIMAL(5, 2), nullable=False, default=0)
    
    # Relationships
    check = relationship("Check", back_populates="sources")
    source_document = relationship("CorpusDocument", back_populates="check_sources")
    
    def __repr__(self):
        return f"<CheckSource(id={self.id}, doc_id={self.source_doc_id}, score={self.score}%)>"
