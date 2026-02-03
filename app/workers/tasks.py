"""
Celery background tasks for AI content checking.
"""
import os
import uuid
from datetime import datetime
from typing import Optional

from app.workers.celery_app import celery_app
from app.database import SessionLocal
from app.config import get_settings
from app.models.check import Check, CheckStatus
from app.models.check_result import CheckResult
from app.services.ai_detector import analyze_text

settings = get_settings()


def get_db_session():
    """Get database session for worker context."""
    return SessionLocal()


@celery_app.task(bind=True, max_retries=3)
def process_check(self, check_id_hex: str):
    """
    Process an AI content check job.
    
    Args:
        check_id_hex: UUID hex string of the check
    """
    db = get_db_session()
    check = None
    
    try:
        # Get check record
        check_id = uuid.UUID(check_id_hex).bytes
        check = db.query(Check).filter(Check.id == check_id).first()
        
        if not check:
            return {"error": "Check not found"}
        
        # Update status to processing
        check.status = CheckStatus.PROCESSING
        db.commit()
        
        # Get or extract text
        if check.extracted_text_path and os.path.exists(check.extracted_text_path):
            with open(check.extracted_text_path, 'r', encoding='utf-8') as f:
                text = f.read()
        else:
            text = "Sample text for testing"  # Placeholder
        
        # Analyze for AI-generated content
        import asyncio
        
        # Run AI analysis
        ai_result = asyncio.run(analyze_text(text))
        ai_score = ai_result.score
        
        # Create result record (plagiarism_score set to 0 - feature removed)
        result = CheckResult(
            check_id=check_id,
            plagiarism_score=0,  # Deprecated - plagiarism feature removed
            ai_score=ai_score
        )
        db.add(result)
        
        # Update check status
        check.status = CheckStatus.DONE
        check.finished_at = datetime.utcnow()
        db.commit()
        
        # AUTO-CLEANUP: Delete input file after successful processing
        if check.extracted_text_path and os.path.exists(check.extracted_text_path):
            try:
                os.remove(check.extracted_text_path)
                check.extracted_text_path = None  # Clear the path since file is deleted
                db.commit()
            except Exception as cleanup_err:
                pass  # Don't fail the task if cleanup fails
        
        return {
            "status": "success",
            "check_id": check_id_hex,
            "ai_score": ai_score
        }
        
    except Exception as e:
        # Mark as failed
        if check:
            check.status = CheckStatus.FAILED
            db.commit()
        
        # Retry on failure
        raise self.retry(exc=e)
    
    finally:
        db.close()


# Removed: index_corpus_document and reindex_all_corpus tasks (plagiarism feature removed)
