from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from sqlalchemy.orm import Session
from typing import Optional, Union
import uuid
import struct
from datetime import datetime, date

from app.database import get_db
from app.config import get_settings
from app.api.deps import require_user, require_premium
from app.schemas.check import (
    CheckCreateResponse, CheckResultResponse, CheckHistoryResponse,
    CheckListItem, CheckStatus
)
from app.schemas.user import UserProfileResponse, UserResponse, SubscriptionResponse, PlanResponse
from app.models.user import User
from app.models.check import Check, CheckStatus as CheckStatusModel, InputType
from app.models.check_result import CheckResult
# Removed: CheckSource, SegmentMatch, CorpusDocument models (plagiarism feature removed)
from app.models.usage_daily import UsageDaily, SubjectType
from app.services.check_processor import process_check_sync
from app.services.text_extractor import extract_text_from_bytes
from app.services.text_storage import save_input_text, read_input_text
from app.services.ai_detector import analyze_ai_highlights, analyze_ai_sentences, clean_text_for_display

router = APIRouter()
settings = get_settings()


def count_words(text: str) -> int:
    """Count words in text."""
    return len(text.split())


def compute_progress_percent(check: Check) -> int:
    """Compute best-effort progress percent for queued/processing checks."""
    if check.status == CheckStatusModel.DONE:
        return 100
    if check.status == CheckStatusModel.FAILED:
        return 0

    estimated = 0
    if check.config_snapshot and isinstance(check.config_snapshot, dict):
        estimated = int(check.config_snapshot.get("estimated_time_seconds") or 0)

    if not estimated:
        estimated = max(15, check.word_count // 100)

    elapsed = max(0, int((datetime.utcnow() - check.created_at).total_seconds()))
    if estimated <= 0:
        return 10 if check.status == CheckStatusModel.QUEUED else 50
    return min(99, max(5, int((elapsed / estimated) * 100)))


def user_id_to_bytes(user_id: int) -> bytes:
    """Convert integer user ID to 16-byte representation for DB storage."""
    return struct.pack('>Q', user_id).rjust(16, b'\x00')


@router.get(
    "/me",
    response_model=UserProfileResponse,
    summary="Get current user profile"
)
async def get_profile(
    user: User = Depends(require_user),
    db: Session = Depends(get_db)
):
    """Get current user profile with subscription info."""
    subscription = user.get_active_subscription()
    
    # Get today's usage
    today = date.today()
    usage = db.query(UsageDaily).filter(
        UsageDaily.subject_type == SubjectType.USER,
        UsageDaily.subject_id == user_id_to_bytes(user.id),
        UsageDaily.usage_date == today
    ).first()
    
    usage_today = usage.checks_used if usage else 0
    
    # Determine limit based on subscription
    if subscription:
        usage_limit = subscription.plan.monthly_checks
    else:
        usage_limit = settings.registered_daily_checks
    
    return UserProfileResponse(
        user=UserResponse(
            id=user.id,
            email=user.email,
            name=user.name,
            role=user.role.value,
            created_at=user.created_at
        ),
        subscription=SubscriptionResponse(
            id=subscription.id,
            plan=PlanResponse.model_validate(subscription.plan),
            status=subscription.status.value,
            start_at=subscription.start_at,
            end_at=subscription.end_at
        ) if subscription else None,
        usage_today=usage_today,
        usage_limit=usage_limit
    )


@router.post(
    "/check",
    response_model=CheckCreateResponse,
    summary="Submit authenticated plagiarism check"
)
async def create_premium_check(
    text: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    user: User = Depends(require_user),
    db: Session = Depends(get_db)
):
    """
    Submit text or file for plagiarism check (authenticated).
    
    Limits based on subscription plan or registered tier.
    """
    if not text and not file:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either text or file must be provided"
        )
    
    subscription = user.get_active_subscription()
    
    # Determine limits
    if subscription:
        max_words = subscription.plan.max_words_per_check
        can_export_pdf = subscription.plan.can_export_pdf
    else:
        # Registered User (Free)
        max_words = settings.registered_max_words
        can_export_pdf = False
    
    # Extract text from file if provided
    input_type = InputType.TEXT
    if file:
        content = await file.read()
        filename = (file.filename or "").lower()
        if filename.endswith('.txt'):
            text = content.decode('utf-8')
            input_type = InputType.TXT
        elif filename.endswith('.pdf'):
            input_type = InputType.PDF
            extracted = extract_text_from_bytes(content, filename)
            if not extracted:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Failed to extract text from PDF file"
                )
            text = extracted.strip()
        elif filename.endswith('.docx'):
            input_type = InputType.DOCX
            extracted = extract_text_from_bytes(content, filename)
            if not extracted:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Failed to extract text from DOCX file"
                )
            text = extracted.strip()
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported file type. Allowed: PDF, DOCX, TXT"
            )
    
    word_count = count_words(text)
    
    if word_count > max_words:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Text exceeds your limit of {max_words} words. Please upgrade for more."
        )
    
    estimated_time_seconds = max(15, word_count // 100)
    check_id_bytes = uuid.uuid4().bytes
    check_id_hex = uuid.UUID(bytes=check_id_bytes).hex
    input_path = save_input_text(text, check_id_hex)
    # Create check record
    check = Check(
        id=check_id_bytes,
        subject_type=SubjectType.USER,
        subject_id=user_id_to_bytes(user.id),
        input_type=input_type,
        word_count=word_count,
        status=CheckStatusModel.QUEUED,
        extracted_text_path=input_path,
        config_snapshot={
            "max_words": max_words,
            "lsh_threshold": settings.lsh_threshold,
            "shingle_size": settings.shingle_size,
            "can_export_pdf": can_export_pdf,
            "estimated_time_seconds": estimated_time_seconds
        }
    )
    db.add(check)
    
    # Get today's usage to check limits
    today = date.today()
    usage = db.query(UsageDaily).filter(
        UsageDaily.subject_type == SubjectType.USER,
        UsageDaily.subject_id == user_id_to_bytes(user.id),
        UsageDaily.usage_date == today
    ).first()
    
    # Determine limits
    if subscription:
        daily_limit = float('inf') # Simplified for monthly plans, or calculate real monthly usage
        # Ideally we should check monthly limit, but schema users UsageDaily. 
        # For now, let's assume the plan.monthly_checks is actually a "quota".
        # If we really want daily limits for plans, we need daily_checks in Plan.
        # However, the prompt implies "sesuai paket".
        # Let's check if there is a 'daily' limit or if we aggregate for month.
        # Since the usage table is daily, checking monthly requires summing up.
        
        # Strategy: Strict daily limit for Free, but what about Premium?
        # If Plan has monthly_checks=1000, we shouldn't block daily unless we check the whole month.
        # Let's strictly calculate used_this_month.
        pass
    else:
        daily_limit = settings.registered_daily_checks

    # We need to sum usage for the current billing period if it's a subscription
    # or just today for free users.
    
    usage_count = 0
    if usage:
        usage_count = usage.checks_used

    if subscription:
        # Calculate start of current billing period
        # Simple approximation: 1st of month to now, or last 30 days. 
        # Better: use proper billing cycle. For this MVP/SKripsi, let's use "Current Month" or "Last 30 Days".
        # Let's count usage for the current calendar month.
        first_day_month = date(today.year, today.month, 1)
        monthly_usage = db.query(UsageDaily).filter(
            UsageDaily.subject_type == SubjectType.USER,
            UsageDaily.subject_id == user_id_to_bytes(user.id),
            UsageDaily.usage_date >= first_day_month
        ).all()
        current_month_used = sum(u.checks_used for u in monthly_usage)
        
        if current_month_used >= subscription.plan.monthly_checks:
             raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail=f"You have reached your monthly limit of {subscription.plan.monthly_checks} checks."
            )
    else:
        # Registered Free User: Daily Limit
        if usage_count >= settings.registered_daily_checks:
             raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail=f"You have reached your free daily limit of {settings.registered_daily_checks} checks. Please upgrade."
            )

    # Initialize usage if not exists (re-query if needed or just use logic)
    if not usage:
        usage = UsageDaily(
            subject_type=SubjectType.USER,
            subject_id=user_id_to_bytes(user.id),
            usage_date=today,
            checks_used=0,
            words_used=0
        )
        db.add(usage)
    
    usage.checks_used += 1
    usage.words_used += word_count
    
    db.commit()
    db.refresh(check)
    
    # Process check synchronously (for development without Celery)
    # In production, use: from app.workers.tasks import process_check; process_check.delay(check.id_hex)
    await process_check_sync(db, check, text)
    db.refresh(check)
    
    return CheckCreateResponse(
        check_id=check.id_hex,
        status=CheckStatus(check.status.value),
        word_count=word_count,
        estimated_time_seconds=estimated_time_seconds
    )


@router.get(
    "/history",
    response_model=CheckHistoryResponse,
    summary="Get check history"
)
async def get_history(
    page: int = 1,
    page_size: int = 20,
    user: User = Depends(require_user),
    db: Session = Depends(get_db)
):
    """Get paginated check history for current user."""
    user_id_bytes = user_id_to_bytes(user.id)
    
    query = db.query(Check).filter(
        Check.subject_type == SubjectType.USER,
        Check.subject_id == user_id_bytes
    ).order_by(Check.created_at.desc())
    
    total = query.count()
    checks = query.offset((page - 1) * page_size).limit(page_size).all()
    
    items = []
    for check in checks:
        item = CheckListItem(
            check_id=check.id_hex,
            word_count=check.word_count,
            status=CheckStatus(check.status.value),
            created_at=check.created_at
        )
        if check.result:
            item.ai_score = float(check.result.ai_score)
        items.append(item)
    
    return CheckHistoryResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size
    )


@router.get(
    "/check/{check_id}",
    response_model=CheckResultResponse,
    summary="Get premium check result"
)
async def get_premium_check_result(
    check_id: str,
    user: User = Depends(require_user),
    db: Session = Depends(get_db)
):
    """Get check result (must be owner)."""
    try:
        check_uuid = uuid.UUID(check_id).bytes
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid check ID format"
        )
    
    user_id_bytes = user_id_to_bytes(user.id)
    
    check = db.query(Check).filter(
        Check.id == check_uuid,
        Check.subject_type == SubjectType.USER,
        Check.subject_id == user_id_bytes
    ).first()
    
    if not check:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Check not found"
        )
    
    input_text = read_input_text(check.extracted_text_path)
    display_text = clean_text_for_display(input_text or "")
    response = CheckResultResponse(
        check_id=check.id_hex,
        status=CheckStatus(check.status.value),
        word_count=check.word_count,
        text=display_text,
        progress_percent=compute_progress_percent(check),
        created_at=check.created_at,
        finished_at=check.finished_at
    )
    
    if check.status == CheckStatusModel.DONE and check.result:
        response.ai_score = float(check.result.ai_score)
        response.ai_confidence = check.result.ai_confidence
        response.ai_method = check.result.ai_method
        if check.result.ai_highlights:
            response.ai_highlights = check.result.ai_highlights
        else:
            highlights = await analyze_ai_highlights(display_text, overall_ai_score=float(check.result.ai_score))
            response.ai_highlights = [
                {"start": h["start"], "end": h["end"], "score": h["score"]}
                for h in highlights
            ]
        if check.result.ai_sentences:
            response.ai_sentences = check.result.ai_sentences
        else:
            response.ai_sentences = await analyze_ai_sentences(display_text)
    
    return response


@router.delete(
    "/history",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete all check history"
)
async def delete_history(
    user: User = Depends(require_user),
    db: Session = Depends(get_db)
):
    """
    Delete all checks and associated data for current user.
    Also deletes the input text files from disk.
    """
    import os
    
    user_id_bytes = user_id_to_bytes(user.id)
    
    # Get all checks for this user to delete associated files
    checks = db.query(Check).filter(
        Check.subject_type == SubjectType.USER,
        Check.subject_id == user_id_bytes
    ).all()
    
    for check in checks:
        # Delete input file if it exists
        if check.extracted_text_path and os.path.exists(check.extracted_text_path):
            try:
                os.remove(check.extracted_text_path)
            except OSError:
                pass # Ignore errors during file deletion
    
    # Delete all checks (cascades to results, sources, etc.)
    db.query(Check).filter(
        Check.subject_type == SubjectType.USER,
        Check.subject_id == user_id_bytes
    ).delete(synchronize_session=False)
    
    db.commit()
    return None


@router.delete(
    "/check/{check_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete single check"
)
async def delete_single_check(
    check_id: str,
    user: User = Depends(require_user),
    db: Session = Depends(get_db)
):
    """
    Delete a single check and its associated data/file.
    """
    import os
    
    try:
        check_uuid = uuid.UUID(check_id).bytes
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid check ID format"
        )
    
    user_id_bytes = user_id_to_bytes(user.id)
    
    check = db.query(Check).filter(
        Check.id == check_uuid,
        Check.subject_type == SubjectType.USER,
        Check.subject_id == user_id_bytes
    ).first()
    
    if not check:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Check not found"
        )
    
    # Delete physical file
    if check.extracted_text_path and os.path.exists(check.extracted_text_path):
        try:
            os.remove(check.extracted_text_path)
        except OSError:
            pass

    db.delete(check)
    db.commit()
    return None


@router.post(
    "/humanize/{check_id}",
    summary="Humanize AI-detected text"
)
async def humanize_premium_check(
    check_id: str,
    user: User = Depends(require_user),
    db: Session = Depends(get_db)
):
    """
    Humanize AI-detected text for authenticated users.
    """
    from app.services.ai_humanizer import humanize_text
    from app.services.text_storage import read_input_text, _inputs_dir
    import os
    
    try:
        check_uuid = uuid.UUID(check_id).bytes
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid check ID format"
        )
    
    user_id_bytes = user_id_to_bytes(user.id)
    
    check = db.query(Check).filter(
        Check.id == check_uuid,
        Check.subject_type == SubjectType.USER,
        Check.subject_id == user_id_bytes
    ).first()
    
    if not check:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Check not found"
        )
    
    if check.status != CheckStatusModel.DONE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Check must be completed before humanizing"
        )
    
    # Get original text - try file first, then fallback
    input_text = None
    
    if check.extracted_text_path:
        input_text = read_input_text(check.extracted_text_path)
    
    if not input_text:
        fallback_path = os.path.join(_inputs_dir(), f"{check.id_hex}.txt")
        if os.path.exists(fallback_path):
            input_text = read_input_text(fallback_path)
    
    if not input_text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Teks tidak tersedia. Coba submit teks baru untuk analisis."
        )
    
    # Humanize the text
    try:
        humanized = await humanize_text(input_text)
    except Exception as e:
        print(f"[Humanize] Error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Gagal memproses teks. Pastikan Ollama LLM berjalan."
        )
    
    if not humanized:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Ollama LLM tidak tersedia. Jalankan: ollama serve"
        )
    
    return {
        "check_id": check_id,
        "original_text": input_text,
        "humanized_text": humanized
    }

