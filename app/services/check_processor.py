from datetime import datetime
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.check import Check, CheckStatus as CheckStatusModel
from app.models.check_result import CheckResult
from app.services.ai_detector import analyze_text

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

        # Create result record
        result = CheckResult(
            check_id=check.id,
            plagiarism_score=0,  # Deprecated - plagiarism feature removed
            ai_score=ai_score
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

