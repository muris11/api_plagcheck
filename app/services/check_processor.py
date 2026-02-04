from datetime import datetime
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.check import Check, CheckStatus as CheckStatusModel
from app.models.check_result import CheckResult
from app.services.ai_detector import analyze_text, analyze_ai_highlights, analyze_ai_sentences, clean_text_for_display

settings = get_settings()


async def process_check_sync(db: Session, check: Check, text: str) -> None:
    """
    Process document check synchronously.
    For development without Celery worker.
    Now only performs AI content detection (plagiarism feature removed).
    """
    try:
        check.status = CheckStatusModel.PROCESSING
        db.commit()

        # Analyze for AI content
        ai_result = await analyze_text(text)
        ai_score = ai_result.score
        display_text = clean_text_for_display(text)
        highlights = await analyze_ai_highlights(display_text)
        sentences = await analyze_ai_sentences(display_text)

        # Create result record
        result = CheckResult(
            check_id=check.id,
            plagiarism_score=0,  # Deprecated - plagiarism feature removed
            ai_score=ai_score,
            ai_confidence=ai_result.confidence,
            ai_method=ai_result.method,
            ai_highlights=highlights,
            ai_sentences=sentences
        )
        db.add(result)

        # Mark as done
        check.status = CheckStatusModel.DONE
        check.finished_at = datetime.utcnow()
        db.commit()

    except Exception as exc:
        check.status = CheckStatusModel.FAILED
        db.commit()
        print(f"Check processing failed: {exc}")
        import traceback
        traceback.print_exc()
