from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional, Union
from pydantic import BaseModel
from datetime import datetime
import hashlib
import os
import json

from app.database import get_db
from app.config import get_settings
from app.api.deps import require_admin
from app.models.user import User
from app.models.corpus_document import CorpusDocument, SourceType
from app.models.system_config import SystemConfig
from app.models.payment import PaymentProof, PaymentStatus
from app.services.plan_schema import ensure_plans_schema

router = APIRouter()
settings = get_settings()


# Schemas for admin endpoints
class CorpusDocumentResponse(BaseModel):
    id: int
    title: str
    source_type: str
    sha256: str
    is_active: bool
    algo_version: str
    indexed_at: Optional[datetime]
    created_at: datetime
    
    class Config:
        from_attributes = True


class CorpusListResponse(BaseModel):
    items: List[CorpusDocumentResponse]
    total: int


class CorpusUpdateRequest(BaseModel):
    is_active: Optional[bool] = None
    reindex: Optional[bool] = None


class SystemConfigResponse(BaseModel):
    app_name: str
    free_max_words: int
    free_daily_checks: int
    lsh_threshold: float
    shingle_size: int
    max_sources_display: int
    minhash_num_perm: int
    ai_detection_mode: str



class SystemConfigUpdate(BaseModel):
    app_name: Optional[str] = None
    free_max_words: Optional[int] = None
    free_daily_checks: Optional[int] = None
    lsh_threshold: Optional[float] = None
    shingle_size: Optional[int] = None
    max_sources_display: Optional[int] = None
    ai_detection_mode: Optional[str] = None



class AdminStatsResponse(BaseModel):
    total_users: int
    total_checks: int
    checks_today: int
    corpus_docs: int
    pending_checks: int
    pending_payments: int
    weekly_activity: List[dict]
    plan_distribution: List[dict]


class CheckActivityItem(BaseModel):
    check_id: str
    word_count: int
    status: str
    created_at: datetime
    plagiarism_score: Optional[float] = None
    ai_score: Optional[float] = None


@router.get(
    "/stats",
    response_model=AdminStatsResponse,
    summary="Get admin dashboard statistics"
)
async def get_admin_stats(
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Get system statistics for admin dashboard."""
    from app.models.check import Check, CheckStatus as CheckStatusModel
    from app.models.subscription import Subscription, SubscriptionStatus
    from app.models.plan import Plan
    from datetime import date, timedelta
    
    total_users = db.query(User).count()
    total_checks = db.query(Check).count()
    
    today = date.today()
    checks_today = db.query(Check).filter(
        func.date(Check.created_at) == today
    ).count()
    
    corpus_docs = db.query(CorpusDocument).count()
    
    pending_checks = db.query(Check).filter(
        Check.status.in_([CheckStatusModel.QUEUED, CheckStatusModel.PROCESSING])
    ).count()

    pending_payments = db.query(PaymentProof).filter(
        PaymentProof.status == PaymentStatus.PENDING
    ).count()

    # Weekly Activity (Last 7 days)
    weekly_activity = []
    for i in range(7):
        day = today - timedelta(days=6-i)
        
        # Count checks for this day
        checks_count = db.query(Check).filter(func.date(Check.created_at) == day).count()
        
        # Count NEW users for this day
        users_count = db.query(User).filter(func.date(User.created_at) == day).count()
        
        weekly_activity.append({
            "name": day.strftime("%A")[:3], # Mon, Tue...
            "checks": checks_count,
            "users": users_count
        })

    # Plan Distribution
    # Count Active Subscriptions per Plan
    plans = db.query(Plan).all()
    plan_counts = {}
    
    # Initialize with 0
    plan_counts["Free"] = 0 # Will calculate free as Total Users - Active Subs
    for p in plans:
        plan_counts[p.name] = 0

    active_subs = db.query(Subscription).filter(Subscription.status == SubscriptionStatus.ACTIVE).all()
    
    users_with_sub = 0
    for sub in active_subs:
        if sub.plan:
            plan_counts[sub.plan.name] = plan_counts.get(sub.plan.name, 0) + 1
            users_with_sub += 1
            
    # Assume rest are free
    plan_counts["Free"] = max(0, total_users - users_with_sub)

    plan_distribution = [
        {"name": name, "value": count, "color": _get_plan_color(name)}
        for name, count in plan_counts.items() if count > 0
    ]
    
    return AdminStatsResponse(
        total_users=total_users,
        total_checks=total_checks,
        checks_today=checks_today,
        corpus_docs=corpus_docs,
        pending_checks=pending_checks,
        pending_payments=pending_payments,
        weekly_activity=weekly_activity,
        plan_distribution=plan_distribution
    )


def _get_plan_color(name: str) -> str:
    colors = {
        "Free": "#94A3B8",
        "Basic": "#3B82F6",
        "Pro": "#F59E0B",
        "Enterprise": "#10B981"
    }
    return colors.get(name, "#6366F1")


@router.get(
    "/recent-activity",
    response_model=List[CheckActivityItem],
    summary="Get recent system activity"
)
async def get_recent_activity(
    limit: int = 5,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Get most recent checks."""
    from app.models.check import Check
    
    checks = db.query(Check).order_by(Check.created_at.desc()).limit(limit).all()
    
    items = []
    for c in checks:
        item = CheckActivityItem(
            check_id=c.id_hex,
            word_count=c.word_count,
            status=c.status.value,
            created_at=c.created_at
        )
        if c.result:
             item.plagiarism_score = float(c.result.plagiarism_score)
             item.ai_score = float(c.result.ai_score)
        items.append(item)
        
    return items


@router.get(
    "/corpus",
    response_model=CorpusListResponse,
    summary="List all corpus documents"
)
async def list_corpus(
    page: int = 1,
    page_size: int = 50,
    is_active: Optional[bool] = None,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """List all corpus documents with pagination."""
    query = db.query(CorpusDocument)
    
    if is_active is not None:
        query = query.filter(CorpusDocument.is_active == is_active)
    
    total = query.count()
    items = query.order_by(CorpusDocument.created_at.desc()).offset(
        (page - 1) * page_size
    ).limit(page_size).all()
    
    return CorpusListResponse(
        items=[CorpusDocumentResponse(
            id=doc.id,
            title=doc.title,
            source_type=doc.source_type.value,
            sha256=doc.sha256,
            is_active=doc.is_active,
            algo_version=doc.algo_version,
            indexed_at=doc.indexed_at,
            created_at=doc.created_at
        ) for doc in items],
        total=total
    )


@router.post(
    "/corpus",
    response_model=CorpusDocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload new corpus document"
)
async def upload_corpus(
    file: UploadFile = File(...),
    title: str = None,
    source_type: SourceType = SourceType.INTERNAL,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Upload a new document to the corpus."""
    # Read file content
    content = await file.read()
    sha256 = hashlib.sha256(content).hexdigest()
    
    # Check for duplicate
    existing = db.query(CorpusDocument).filter(CorpusDocument.sha256 == sha256).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Document already exists with ID {existing.id}"
        )
    
    # Save file
    os.makedirs(settings.corpus_path, exist_ok=True)
    filename = f"{sha256}_{file.filename}"
    filepath = os.path.join(settings.corpus_path, filename)
    
    with open(filepath, 'wb') as f:
        f.write(content)
    
    # Create record
    doc = CorpusDocument(
        title=title or file.filename,
        source_type=source_type,
        storage_path=filepath,
        sha256=sha256,
        algo_version="v1.0",
        is_active=False  # Needs indexing first
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    
    # TODO: Trigger async indexing job
    
    return CorpusDocumentResponse(
        id=doc.id,
        title=doc.title,
        source_type=doc.source_type.value,
        sha256=doc.sha256,
        is_active=doc.is_active,
        algo_version=doc.algo_version,
        indexed_at=doc.indexed_at,
        created_at=doc.created_at
    )


@router.patch(
    "/corpus/{doc_id}",
    response_model=CorpusDocumentResponse,
    summary="Update corpus document"
)
async def update_corpus(
    doc_id: int,
    data: CorpusUpdateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Update corpus document status or trigger reindex."""
    doc = db.query(CorpusDocument).filter(CorpusDocument.id == doc_id).first()
    
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )
    
    if data.is_active is not None:
        doc.is_active = data.is_active
    
    if data.reindex:
        # TODO: Trigger reindex job
        doc.algo_version = "v1.0"  # Update to current version
        doc.indexed_at = None  # Mark as pending reindex
    
    db.commit()
    db.refresh(doc)
    
    return CorpusDocumentResponse(
        id=doc.id,
        title=doc.title,
        source_type=doc.source_type.value,
        sha256=doc.sha256,
        is_active=doc.is_active,
        algo_version=doc.algo_version,
        indexed_at=doc.indexed_at,
        created_at=doc.created_at
    )


@router.delete(
    "/corpus/{doc_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete corpus document"
)
async def delete_corpus(
    doc_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Delete a corpus document."""
    doc = db.query(CorpusDocument).filter(CorpusDocument.id == doc_id).first()
    
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )
    
    # Delete file if exists
    if doc.storage_path and os.path.exists(doc.storage_path):
        os.remove(doc.storage_path)
    if doc.text_path and os.path.exists(doc.text_path):
        os.remove(doc.text_path)
    
    db.delete(doc)
    db.commit()


@router.get(
    "/config",
    response_model=SystemConfigResponse,
    summary="Get system configuration"
)
async def get_config(
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Get current system configuration."""
    # Ensure table exists and load singleton config
    from app.database import Base
    Base.metadata.create_all(bind=db.get_bind())

    config_row = db.query(SystemConfig).first()
    if not config_row:
        config_row = SystemConfig(
            app_name=settings.app_name,
            free_max_words=settings.free_max_words,
            free_daily_checks=settings.free_daily_checks,
            lsh_threshold=settings.lsh_threshold,
            shingle_size=settings.shingle_size,
            max_sources_display=settings.max_sources_display,
            minhash_num_perm=settings.minhash_num_perm,
            ai_detection_mode=settings.ai_detection_mode
        )
        db.add(config_row)
        db.commit()
        db.refresh(config_row)

    return SystemConfigResponse(
        app_name=config_row.app_name,
        free_max_words=config_row.free_max_words,
        free_daily_checks=config_row.free_daily_checks,
        lsh_threshold=config_row.lsh_threshold,
        shingle_size=config_row.shingle_size,
        max_sources_display=config_row.max_sources_display,
        minhash_num_perm=config_row.minhash_num_perm,
        ai_detection_mode=config_row.ai_detection_mode
    )


@router.put(
    "/config",
    response_model=SystemConfigResponse,
    summary="Update system configuration"
)
async def update_config(
    config: SystemConfigUpdate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Update system configuration.
    
    Note: Changes are applied to environment. Restart may be needed for some settings.
    """
    # In production, this would persist to DB or config file
    # For now, just return current settings
    from app.database import Base
    Base.metadata.create_all(bind=db.get_bind())

    config_row = db.query(SystemConfig).first()
    if not config_row:
        config_row = SystemConfig(
            app_name=settings.app_name,
            free_max_words=settings.free_max_words,
            free_daily_checks=settings.free_daily_checks,
            lsh_threshold=settings.lsh_threshold,
            shingle_size=settings.shingle_size,
            max_sources_display=settings.max_sources_display,
            minhash_num_perm=settings.minhash_num_perm,
            ai_detection_mode=settings.ai_detection_mode
        )
        db.add(config_row)

    if config.app_name is not None:
        config_row.app_name = config.app_name
    if config.free_max_words is not None:
        config_row.free_max_words = config.free_max_words
    if config.free_daily_checks is not None:
        config_row.free_daily_checks = config.free_daily_checks
    if config.lsh_threshold is not None:
        config_row.lsh_threshold = config.lsh_threshold
    if config.shingle_size is not None:
        config_row.shingle_size = config.shingle_size
    if config.max_sources_display is not None:
        config_row.max_sources_display = config.max_sources_display
    if config.ai_detection_mode is not None:
        config_row.ai_detection_mode = config.ai_detection_mode

    db.commit()
    db.refresh(config_row)
    return SystemConfigResponse(
        app_name=config_row.app_name,
        free_max_words=config_row.free_max_words,
        free_daily_checks=config_row.free_daily_checks,
        lsh_threshold=config_row.lsh_threshold,
        shingle_size=config_row.shingle_size,
        max_sources_display=config_row.max_sources_display,
        minhash_num_perm=config_row.minhash_num_perm,
        ai_detection_mode=config_row.ai_detection_mode
    )


# --- Plan Management ---

class PlanSchema(BaseModel):
    id: int
    name: str
    max_words_per_check: int
    monthly_checks: int
    can_export_pdf: bool
    price: float
    duration_months: int
    description: Optional[str]
    features: Optional[str]
    is_active: bool
    sort_order: int
    
    class Config:
        from_attributes = True

class PlanCreate(BaseModel):
    name: str
    max_words_per_check: int
    monthly_checks: int
    can_export_pdf: bool
    price: float
    duration_months: int = 1
    description: Optional[str] = None
    features: Optional[Union[str, List[str]]] = None
    is_active: bool = True
    sort_order: int = 0


@router.get("/plans", response_model=List[PlanSchema])
async def list_plans(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    from app.models.plan import Plan
    ensure_plans_schema(db)
    return db.query(Plan).order_by(Plan.sort_order).all()


def normalize_plan_features(value: Optional[Union[str, List[str]]]) -> Optional[str]:
    """Normalize plan features to JSON string for storage."""
    if value is None:
        return None
    if isinstance(value, list):
        cleaned = [str(item).strip() for item in value if str(item).strip()]
        return json.dumps(cleaned, ensure_ascii=False) if cleaned else None
    text = str(value).strip()
    return text or None


@router.post("/plans", response_model=PlanSchema)
async def create_plan(plan: PlanCreate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    from app.models.plan import Plan
    ensure_plans_schema(db)
    existing = db.query(Plan).filter(Plan.name == plan.name).first()
    if existing:
        raise HTTPException(status_code=409, detail="Plan name already exists")

    data = plan.dict()
    if data.get("description") is not None:
        data["description"] = str(data["description"])[:255]
    data["features"] = normalize_plan_features(plan.features)
    if data["features"]:
        data["features"] = str(data["features"])[:1000]
    db_plan = Plan(**data)
    db.add(db_plan)
    db.commit()
    db.refresh(db_plan)
    return db_plan


@router.put("/plans/{plan_id}", response_model=PlanSchema)
async def update_plan(plan_id: int, plan: PlanCreate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    from app.models.plan import Plan
    ensure_plans_schema(db)
    db_plan = db.query(Plan).filter(Plan.id == plan_id).first()
    if not db_plan:
        raise HTTPException(status_code=404, detail="Plan not found")

    data = plan.dict()
    if data.get("description") is not None:
        data["description"] = str(data["description"])[:255]
    data["features"] = normalize_plan_features(plan.features)
    if data["features"]:
        data["features"] = str(data["features"])[:1000]

    for key, value in data.items():
        setattr(db_plan, key, value)
    
    db.commit()
    db.refresh(db_plan)
    return db_plan


@router.delete("/plans/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_plan(plan_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    from app.models.plan import Plan
    db_plan = db.query(Plan).filter(Plan.id == plan_id).first()
    if not db_plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    db.delete(db_plan)
    db.commit()


# --- User Management ---

class UserSchema(BaseModel):
    id: int
    email: str
    name: str
    role: str
    is_active: bool
    created_at: datetime
    active_plan: Optional[str] = None
    
    class Config:
        from_attributes = True


@router.get("/users", response_model=List[UserSchema])
async def list_users(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    users = db.query(User).order_by(User.id.desc()).limit(100).all()
    items = []
    for u in users:
        sub = u.get_active_subscription()
        items.append(UserSchema(
            id=u.id,
            email=u.email,
            name=u.name,
            role=u.role.value if hasattr(u.role, "value") else u.role,
            is_active=u.is_active,
            created_at=u.created_at,
            active_plan=sub.plan.name if sub else None
        ))
    return items


class PaymentListItem(BaseModel):
    id: int
    user_id: int
    user_email: str
    plan_id: int
    plan_name: str
    amount: int
    method: str
    status: str
    created_at: datetime
    reviewed_at: Optional[datetime] = None
    note: Optional[str] = None
    proof_url: Optional[str] = None


class PaymentReviewRequest(BaseModel):
    status: str  # approved | rejected
    note: Optional[str] = None


@router.get("/payments", response_model=List[PaymentListItem])
async def list_payments(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    payments = db.query(PaymentProof).order_by(PaymentProof.created_at.desc()).all()
    
    # Base URL for uploads
    base_url = "/uploads/" 

    items = []
    for p in payments:
        try:
            proof_url = None
            if p.proof_path:
                # proof_path is relative path, extract filename for URL
                filename = os.path.basename(p.proof_path)
                proof_url = f"{base_url}payments/{filename}"
            
            # Safe access to user relationship
            user_email = p.user.email if p.user else "Deleted User"
            
            items.append(PaymentListItem(
                id=p.id,
                user_id=p.user_id,
                user_email=user_email,
                plan_id=p.plan_id,
                plan_name=p.plan.name,
                amount=p.amount,
                method=p.method,
                status=p.status.value,
                created_at=p.created_at,
                reviewed_at=p.reviewed_at,
                note=p.note,
                proof_url=proof_url
            ))
        except Exception as e:
            print(f"Error processing payment {p.id}: {e}")
            continue # Skip problematic records instead of crashing entire list

    return items


@router.put("/payments/{payment_id}")
async def review_payment(
    payment_id: int,
    payload: PaymentReviewRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    payment = db.query(PaymentProof).filter(PaymentProof.id == payment_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")

    if payload.status not in ["approved", "rejected"]:
        raise HTTPException(status_code=400, detail="Invalid status")

    payment.status = PaymentStatus.APPROVED if payload.status == "approved" else PaymentStatus.REJECTED
    payment.note = payload.note
    payment.reviewed_at = datetime.utcnow()
    db.commit()

    if payment.status == PaymentStatus.APPROVED:
        # create/replace active subscription
        from app.models.subscription import Subscription, SubscriptionStatus
        from datetime import timedelta

        # expire existing active subscriptions
        db.query(Subscription).filter(
            Subscription.user_id == payment.user_id,
            Subscription.status == SubscriptionStatus.ACTIVE
        ).update({Subscription.status: SubscriptionStatus.EXPIRED})

        start_at = datetime.utcnow()
        duration = payment.plan.duration_months if payment.plan.duration_months else 1
        end_at = start_at + timedelta(days=30 * duration)
        sub = Subscription(
            user_id=payment.user_id,
            plan_id=payment.plan_id,
            status=SubscriptionStatus.ACTIVE,
            start_at=start_at,
            end_at=end_at
        )
        db.add(sub)
        db.commit()

    return {"status": payment.status.value}


class UserCreateAdmin(BaseModel):
    email: str
    password: str
    name: Optional[str] = None
    role: str = "user"


class UserUpdateAdmin(BaseModel):
    name: Optional[str] = None
    role: Optional[str] = None
    password: Optional[str] = None


def _hash_password(password: str) -> str:
    import bcrypt
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


@router.post("/users", response_model=UserSchema, status_code=status.HTTP_201_CREATED)
async def create_user_admin(
    payload: UserCreateAdmin,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=409, detail="Email already exists")
    role_value = payload.role if payload.role in ["user", "admin"] else "user"
    user = User(
        email=payload.email,
        name=payload.name,
        role=role_value,
        password_hash=_hash_password(payload.password)
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.put("/users/{user_id}", response_model=UserSchema)
async def update_user_admin(
    user_id: int,
    payload: UserUpdateAdmin,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if payload.name is not None:
        user.name = payload.name
    if payload.role is not None and payload.role in ["user", "admin"]:
        user.role = payload.role
    if payload.password:
        user.password_hash = _hash_password(payload.password)
    db.commit()
    db.refresh(user)
    return user


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user_admin(
    user_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    if admin.id == user_id:
        raise HTTPException(status_code=400, detail="Cannot delete your own account")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    db.delete(user)
    db.commit()


class UserPlanAssign(BaseModel):
    plan_id: int


@router.put("/users/{user_id}/plan")
async def assign_user_plan(
    user_id: int,
    payload: UserPlanAssign,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    from app.models.plan import Plan
    from app.models.subscription import Subscription, SubscriptionStatus
    from datetime import timedelta

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    plan = db.query(Plan).filter(Plan.id == payload.plan_id, Plan.is_active == True).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")

    db.query(Subscription).filter(
        Subscription.user_id == user_id,
        Subscription.status == SubscriptionStatus.ACTIVE
    ).update({Subscription.status: SubscriptionStatus.EXPIRED})

    start_at = datetime.utcnow()
    duration = plan.duration_months if plan.duration_months else 1
    end_at = start_at + timedelta(days=30 * duration)
    sub = Subscription(
        user_id=user_id,
        plan_id=plan.id,
        status=SubscriptionStatus.ACTIVE,
        start_at=start_at,
        end_at=end_at
    )
    db.add(sub)
    db.commit()
    return {"status": "ok"}

