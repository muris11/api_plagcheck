from sqlalchemy import Column, BigInteger, String, Enum, Boolean, LargeBinary, DateTime, TIMESTAMP, func
from sqlalchemy.orm import relationship
from app.database import Base
import enum


class SourceType(str, enum.Enum):
    """Corpus document source type."""
    INTERNAL = "internal"
    JOURNAL = "journal"
    THESIS = "thesis"


class CorpusDocument(Base):
    """
    corpus_documents table - Source documents for plagiarism comparison.
    
    Stores document metadata and MinHash fingerprint for fast similarity search.
    
    Relationships:
    - 1:N with check_sources
    - 1:N with segment_matches
    """
    __tablename__ = "corpus_documents"
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    title = Column(String(255), nullable=False, index=True)
    source_type = Column(Enum(SourceType), nullable=False, default=SourceType.INTERNAL)
    storage_path = Column(String(500), nullable=False)
    text_path = Column(String(500), nullable=True)
    sha256 = Column(String(64), unique=True, nullable=False, index=True)
    is_active = Column(Boolean, default=True, nullable=False, index=True)
    algo_version = Column(String(20), nullable=False, default="v1.0")
    fingerprint_blob = Column(LargeBinary, nullable=True)  # Pickled MinHash
    indexed_at = Column(DateTime, nullable=True)
    created_at = Column(TIMESTAMP, server_default=func.now(), nullable=False)
    
    # Relationships
    check_sources = relationship("CheckSource", back_populates="source_document", lazy="dynamic")
    segment_matches = relationship("SegmentMatch", back_populates="source_document", lazy="dynamic")
    
    def needs_reindex(self, current_version: str) -> bool:
        """Check if document needs reindexing due to version mismatch."""
        return self.algo_version != current_version or self.fingerprint_blob is None
    
    def __repr__(self):
        return f"<CorpusDocument(id={self.id}, title='{self.title[:30]}...', active={self.is_active})>"
