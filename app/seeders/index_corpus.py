"""
Corpus document indexer - creates MinHash fingerprints for plagiarism detection.
Run: python -m app.seeders.index_corpus
"""
from datetime import datetime
from app.database import SessionLocal
from app.models.corpus_document import CorpusDocument
from app.services.plagiarism import create_shingles, create_minhash, serialize_minhash
from app.services.text_extractor import extract_text
from app.config import get_settings

settings = get_settings()


def index_document(db, doc: CorpusDocument) -> bool:
    """
    Create MinHash fingerprint for a corpus document.
    
    Returns True if indexing succeeded.
    """
    print(f"  Indexing: {doc.title}...")
    
    # Get document text
    text = None
    
    # Try to load text from file
    if doc.text_path:
        text = extract_text(doc.text_path)
    elif doc.storage_path:
        text = extract_text(doc.storage_path)
    
    # If no file, use hardcoded sample text for demo
    if not text and doc.title == "Sample Academic Document":
        text = """
        This is a sample academic document for testing purposes.
        Plagiarism detection systems compare input text against a corpus of known documents.
        The MinHash algorithm creates compact signatures of documents for fast similarity comparison.
        Locality Sensitive Hashing (LSH) enables efficient approximate nearest neighbor search.
        Academic integrity is essential for maintaining the value of educational credentials.
        Students must properly cite sources to avoid accusations of plagiarism.
        Original thinking and proper attribution are hallmarks of scholarly work.
        """
    
    if not text:
        print(f"    ✗ No text found for document {doc.id}")
        return False
    
    # Create fingerprint
    try:
        shingles = create_shingles(text, settings.shingle_size)
        minhash = create_minhash(shingles, settings.minhash_num_perm)
        fingerprint = serialize_minhash(minhash)
        
        # Update document
        doc.fingerprint_blob = fingerprint
        doc.indexed_at = datetime.utcnow()
        doc.is_active = True
        db.commit()
        
        print(f"    ✓ Indexed successfully ({len(shingles)} shingles)")
        return True
        
    except Exception as e:
        print(f"    ✗ Indexing failed: {e}")
        return False


def index_all_corpus():
    """Index all corpus documents that need indexing."""
    print("\n📚 Starting corpus indexing...\n")
    
    db = SessionLocal()
    
    try:
        # Get documents needing indexing
        docs = db.query(CorpusDocument).filter(
            CorpusDocument.fingerprint_blob.is_(None) | 
            (CorpusDocument.indexed_at.is_(None))
        ).all()
        
        if not docs:
            # Also get inactive ones
            docs = db.query(CorpusDocument).filter(
                CorpusDocument.is_active == False
            ).all()
        
        if not docs:
            print("No documents to index.\n")
            return
        
        print(f"Found {len(docs)} document(s) to index\n")
        
        success = 0
        for doc in docs:
            if index_document(db, doc):
                success += 1
        
        print(f"\n✅ Indexed {success}/{len(docs)} documents\n")
        
    finally:
        db.close()


if __name__ == "__main__":
    index_all_corpus()
