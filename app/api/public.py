from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form, Request
from sqlalchemy.orm import Session
from typing import Optional, Union, List
import hashlib
import uuid
import os
from datetime import datetime, date, timedelta
import json

from app.database import get_db
from app.config import get_settings
from app.schemas.check import (
    CheckRequest, CheckCreateResponse, PaywallResponse, 
    CheckResultResponse, PaywallReason, CheckStatus
)
from app.schemas.plan import PublicPlanResponse
from app.models.check import Check, CheckStatus as CheckStatusModel, InputType
from app.models.check_result import CheckResult
# Removed: CheckSource and SegmentMatch models (plagiarism feature removed)
from app.models.anonymous_session import AnonymousSession
from app.models.usage_daily import UsageDaily, SubjectType
# Removed: CorpusDocument model (plagiarism feature removed)
from app.models.plan import Plan
from app.models.user import User
from app.models.payment import PaymentProof, PaymentStatus
from app.schemas.payment import PaymentCreateResponse
from app.services.plan_schema import ensure_plans_schema
from app.services.text_storage import save_input_text, read_input_text
from app.services.ai_detector import analyze_ai_highlights, analyze_ai_sentences, clean_text_for_display
from app.services.check_processor import process_check_sync
from app.api.deps import get_client_ip, get_device_fingerprint, require_user
from app.services.text_extractor import extract_text_from_bytes

router = APIRouter()
settings = get_settings()


def count_words(text: str) -> int:
    """Count words in text."""
    return len(text.split())


def parse_plan_features(raw: Optional[str]) -> List[str]:
    """Parse plan features from JSON or newline/semicolon separated string."""
    if not raw:
        return []
    if isinstance(raw, list):
        return [str(item).strip() for item in raw if str(item).strip()]
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return []
        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                return [str(item).strip() for item in parsed if str(item).strip()]
        except json.JSONDecodeError:
            pass
        parts = [part.strip() for part in text.replace(";", "\n").splitlines()]
        return [part for part in parts if part]
    return []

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


def get_or_create_session(db: Session, ip: str, device: str) -> AnonymousSession:
    """Get existing or create new anonymous session."""
    ip_hash = hashlib.sha256(ip.encode()).digest()
    device_hash = hashlib.sha256(device.encode()).digest()
    
    session = db.query(AnonymousSession).filter(
        AnonymousSession.ip_hash == ip_hash,
        AnonymousSession.device_hash == device_hash,
        AnonymousSession.expires_at > datetime.utcnow()
    ).first()
    
    if not session:
        session = AnonymousSession(
            id=uuid.uuid4().bytes,
            ip_hash=ip_hash,
            device_hash=device_hash,
            expires_at=datetime.utcnow() + timedelta(days=1)
        )
        db.add(session)
        db.commit()
        db.refresh(session)
    
    return session


def get_daily_usage(db: Session, session: AnonymousSession) -> UsageDaily:
    """Get or create daily usage record."""
    today = date.today()
    
    usage = db.query(UsageDaily).filter(
        UsageDaily.subject_type == SubjectType.ANONYMOUS,
        UsageDaily.subject_id == session.id,
        UsageDaily.usage_date == today
    ).first()
    
    if not usage:
        usage = UsageDaily(
            subject_type=SubjectType.ANONYMOUS,
            subject_id=session.id,
            usage_date=today,
            checks_used=0,
            words_used=0
        )
        db.add(usage)
        db.commit()
        db.refresh(usage)
    
    return usage


@router.post(
    "/check",
    response_model=Union[CheckCreateResponse, PaywallResponse],
    summary="Submit plagiarism check (free tier)"
)
async def create_check(
    request: Request,
    text: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db)
):
    """
    Submit text or file for plagiarism check (free tier).
    
    **Limits:**
    - Max 1000 words per check
    - Max 5 checks per day
    
    Returns check_id for polling result, or paywall response if limits exceeded.
    """
    # Validate input
    if not text and not file:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either text or file must be provided"
        )
    
    # Extract text from file if provided
    input_type = InputType.TEXT
    if file:
        content = await file.read()
        filename = file.filename.lower()
        
        if filename.endswith('.txt'):
            text = content.decode('utf-8', errors='ignore')
            input_type = InputType.TXT
        elif filename.endswith('.pdf'):
            input_type = InputType.PDF
            extracted = extract_text_from_bytes(content, filename)
            if not extracted:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Failed to extract text from PDF file"
                )
            text = extracted
        elif filename.endswith('.docx'):
            input_type = InputType.DOCX
            extracted = extract_text_from_bytes(content, filename)
            if not extracted:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Failed to extract text from DOCX file"
                )
            text = extracted
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported file type. Allowed: PDF, DOCX, TXT"
            )
    
    # Count words
    word_count = count_words(text)
    
    # Check word limit
    if word_count > settings.free_max_words:
        return PaywallResponse(
            paywall_required=True,
            reason=PaywallReason.WORD_LIMIT,
            message=f"Text exceeds free limit of {settings.free_max_words} words. Please upgrade to Premium.",
            word_count=word_count
        )
    
    # Get/create anonymous session
    client_ip = get_client_ip(request)
    device_fp = get_device_fingerprint(request)
    session = get_or_create_session(db, client_ip, device_fp)
    
    # Check daily quota
    usage = get_daily_usage(db, session)
    remaining = settings.free_daily_checks - usage.checks_used
    
    if remaining <= 0:
        return PaywallResponse(
            paywall_required=True,
            reason=PaywallReason.DAILY_LIMIT,
            message=f"Daily limit of {settings.free_daily_checks} checks reached. Try again tomorrow or upgrade to Premium.",
            remaining_checks=0
        )
    
    # Create check record
    estimated_time_seconds = max(15, word_count // 100)
    check_id_bytes = uuid.uuid4().bytes
    check_id_hex = uuid.UUID(bytes=check_id_bytes).hex
    input_path = save_input_text(text, check_id_hex)
    check = Check(
        id=check_id_bytes,
        subject_type=SubjectType.ANONYMOUS,
        subject_id=session.id,
        input_type=input_type,
        word_count=word_count,
        status=CheckStatusModel.QUEUED,
        extracted_text_path=input_path,
        config_snapshot={
            "free_max_words": settings.free_max_words,
            "lsh_threshold": settings.lsh_threshold,
            "shingle_size": settings.shingle_size,
            "estimated_time_seconds": estimated_time_seconds
        }
    )
    db.add(check)
    
    # Update usage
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
    "/plans",
    response_model=List[PublicPlanResponse],
    summary="Get active subscription plans"
)
async def list_public_plans(
    db: Session = Depends(get_db)
):
    """List active plans for pricing page."""
    ensure_plans_schema(db)
    plans = (
        db.query(Plan)
        .filter(Plan.is_active == True)
        .order_by(Plan.sort_order.asc(), Plan.price.asc(), Plan.id.asc())
        .all()
    )

    return [
        PublicPlanResponse(
            id=plan.id,
            name=plan.name,
            price=float(plan.price),
            duration_months=plan.duration_months,
            description=plan.description,
            features=parse_plan_features(plan.features),
            max_words_per_check=plan.max_words_per_check,
            monthly_checks=plan.monthly_checks,
            can_export_pdf=plan.can_export_pdf
        )
        for plan in plans
    ]


@router.post("/payment-proof", response_model=PaymentCreateResponse)
async def upload_payment_proof(
    plan_id: int = Form(...),
    method: str = Form(...),
    amount: int = Form(...),
    file: UploadFile = File(...),
    user: User = Depends(require_user),
    db: Session = Depends(get_db)
):
    """Upload payment proof for manual verification."""
    plan = db.query(Plan).filter(Plan.id == plan_id, Plan.is_active == True).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")

    method_value = method.lower()
    if method_value not in ["gopay", "dana", "qris"]:
        raise HTTPException(status_code=400, detail="Invalid payment method")

    os.makedirs(settings.uploads_path, exist_ok=True)
    proofs_dir = os.path.join(settings.uploads_path, "payments")
    os.makedirs(proofs_dir, exist_ok=True)
    filename = f"{uuid.uuid4().hex}_{file.filename}"
    path = os.path.join(proofs_dir, filename)
    content = await file.read()
    with open(path, "wb") as handle:
        handle.write(content)

    payment = PaymentProof(
        user_id=user.id,
        plan_id=plan.id,
        amount=amount,
        method=method_value,
        proof_path=path,
        status=PaymentStatus.PENDING
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)

    return PaymentCreateResponse(id=payment.id, status=payment.status.value)


@router.get(
    "/check/{check_id}",
    response_model=CheckResultResponse,
    summary="Get check result"
)
async def get_check_result(
    check_id: str,
    db: Session = Depends(get_db)
):
    """
    Get plagiarism check result by ID.
    
    Poll this endpoint until status is 'done' or 'failed'.
    """
    try:
        check_uuid = uuid.UUID(check_id).bytes
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid check ID format"
        )
    
    check = db.query(Check).filter(Check.id == check_uuid).first()
    if not check:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Check not found"
        )
    
    # Build response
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
    
    # Include results if done
    if check.status == CheckStatusModel.DONE and check.result:
        response.ai_score = float(check.result.ai_score)
        # Pass overall AI score so highlights are proportional to the detection result
        highlights = await analyze_ai_highlights(display_text, overall_ai_score=float(check.result.ai_score))
        response.ai_highlights = [
            {"start": h["start"], "end": h["end"], "score": h["score"]}
            for h in highlights
        ]
        response.ai_sentences = await analyze_ai_sentences(display_text)
        
        # Try to read original text for highlighting
        if check.extracted_text_path:
            try:
                from pathlib import Path
                text_path = Path(check.extracted_text_path)
                if text_path.exists():
                    response.text = text_path.read_text(encoding="utf-8")
            except Exception as e:
                print(f"Could not read extracted text: {e}")
    
    return response


@router.post(
    "/humanize/{check_id}",
    summary="Humanize AI-detected text"
)
async def humanize_ai_text(
    check_id: str,
    db: Session = Depends(get_db)
):
    """
    Humanize AI-detected text to make it sound more natural.
    
    Takes the text from an existing check and rewrites AI-detected portions
    to sound more human-like using a local LLM.
    """
    from app.services.ai_humanizer import humanize_text
    
    try:
        check_uuid = uuid.UUID(check_id).bytes
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid check ID format"
        )
    
    check = db.query(Check).filter(Check.id == check_uuid).first()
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
    
    # Get original text - try file first, then try reading from stored path
    input_text = None
    
    # Method 1: Read from extracted_text_path
    if check.extracted_text_path:
        input_text = read_input_text(check.extracted_text_path)
        if input_text:
            print(f"[Humanize] Read text from file: {check.extracted_text_path}")
    
    # Method 2: Fallback - try to read text from result page cache
    if not input_text:
        # Try reading from default path pattern
        from app.services.text_storage import _inputs_dir
        import os
        fallback_path = os.path.join(_inputs_dir(), f"{check.id_hex}.txt")
        if os.path.exists(fallback_path):
            input_text = read_input_text(fallback_path)
            print(f"[Humanize] Read text from fallback path: {fallback_path}")
    
    if not input_text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Teks tidak tersedia. Coba submit teks baru untuk analisis."
        )
    
    print(f"[Humanize] Processing {len(input_text)} chars for check {check_id}")
    
    # Humanize the text
    try:
        humanized = await humanize_text(input_text)
    except Exception as e:
        print(f"[Humanize] Error during humanization: {e}")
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

