from sqlalchemy import Column, BigInteger, Integer, ForeignKey
from sqlalchemy.dialects.mysql import BINARY
from sqlalchemy.orm import relationship
from app.database import Base


class SegmentMatch(Base):
    """
    segment_matches table - Matched text segments for highlighting.
    
    Stores character offsets for highlighting matched text in the UI.
    
    Relationships:
    - N:1 with checks
    - N:1 with corpus_documents
    """
    __tablename__ = "segment_matches"
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    check_id = Column(BINARY(16), ForeignKey("checks.id", ondelete="CASCADE"), nullable=False, index=True)
    source_doc_id = Column(BigInteger, ForeignKey("corpus_documents.id", ondelete="CASCADE"), nullable=False, index=True)
    target_start = Column(Integer, nullable=False)  # Start character offset (inclusive)
    target_end = Column(Integer, nullable=False)    # End character offset (exclusive)
    score = Column(Integer, nullable=False, default=0)  # Confidence 0-100
    
    # Relationships
    check = relationship("Check", back_populates="segment_matches")
    source_document = relationship("CorpusDocument", back_populates="segment_matches")
    
    def __repr__(self):
        return f"<SegmentMatch(id={self.id}, range=[{self.target_start}:{self.target_end}], score={self.score})>"
