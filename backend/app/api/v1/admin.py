"""Administrator-only review of trainer applications and their private documents."""
from datetime import date, datetime, timezone
import re

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy import delete, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_admin
from app.core.config import settings
from app.db.session import get_db
from app.models.trainer import Trainer
from app.models.trainer_application import TrainerApplication
from app.models.user import User
from app.models.access_log import AccessLog
from app.core.security import hash_password
from app.schemas.auth import RegisterRequest
from app.schemas.trainer_application import ApplicationDecision, TrainerApplicationResponse

router = APIRouter()


@router.get("/users")
async def list_users(
    q: str = Query("", max_length=255),
    role: str = Query("all", pattern="^(all|admin|member|trainer)$"),
    active: str = Query("all", pattern="^(all|active|inactive)$"),
    trainer_status: str = Query("all", pattern="^(all|active|inactive)$"),
    _: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db),
):
    query = select(User)
    if q.strip():
        term = f"%{q.strip().lower()}%"
        query = query.where((func.lower(User.full_name).like(term)) | (func.lower(User.email).like(term)))
    if role == "admin":
        query = query.where(User.is_admin.is_(True))
    elif role == "member":
        query = query.where(User.is_admin.is_(False))
    if active == "active":
        query = query.where(User.is_active.is_(True))
    elif active == "inactive":
        query = query.where(User.is_active.is_(False))
    users = (await db.execute(query.order_by(User.user_id.desc()))).scalars().all()
    user_rows = [
        {"user_id": u.user_id, "full_name": u.full_name, "email": u.email,
         "birth_date": u.birth_date, "is_admin": u.is_admin, "is_active": u.is_active,
         "registration_date": u.registration_date, "account_type": "admin" if u.is_admin else "member",
         "training_focus": None, "qualification_reference": None}
        for u in users
    ]
    trainers = []
    if role in ("all", "trainer"):
        tq = select(Trainer)
        if q.strip():
            term = f"%{q.strip().lower()}%"
            tq = tq.where((func.lower(Trainer.full_name).like(term)) | (func.lower(Trainer.email).like(term)))
        if active == "active":
            tq = tq.where(Trainer.email.is_not(None), Trainer.password_hash.is_not(None))
        elif active == "inactive":
            tq = tq.where((Trainer.email.is_(None)) | (Trainer.password_hash.is_(None)))
        if trainer_status == "active":
            tq = tq.where(Trainer.email.is_not(None), Trainer.password_hash.is_not(None))
        elif trainer_status == "inactive":
            tq = tq.where((Trainer.email.is_(None)) | (Trainer.password_hash.is_(None)))
        trainer_rows = (await db.execute(tq.order_by(Trainer.full_name))).scalars().all()
        trainer_apps = (await db.execute(
            select(TrainerApplication).where(
                TrainerApplication.status == "approved",
                TrainerApplication.qualification_reference.in_([t.qualification_reference for t in trainer_rows]),
            )
        )).scalars().all() if trainer_rows else []
        approved_by_qualification = {app.qualification_reference.lower(): app for app in trainer_apps}
        trainers = [
            {"user_id": -t.trainer_id, "full_name": t.full_name, "email": t.email or "",
             "birth_date": None, "is_admin": False, "is_active": bool(t.email and t.password_hash),
             "registration_date": (approved_by_qualification.get(t.qualification_reference.lower()).reviewed_at
                                   if approved_by_qualification.get(t.qualification_reference.lower()) else None),
             "account_type": "trainer", "training_focus": t.training_focus,
             "qualification_reference": t.qualification_reference}
            for t in trainer_rows
        ]
    if role == "trainer":
        return trainers
    return user_rows + trainers


@router.post("/users", status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: RegisterRequest,
    admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db),
):
    if (await db.execute(select(User.user_id).where(func.lower(User.email) == payload.email.lower()))).scalar_one_or_none():
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.")
    user = User(full_name=payload.full_name, email=payload.email, birth_date=payload.birth_date,
                password_hash=hash_password(payload.password), is_admin=False, is_active=True)
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.")
    await db.refresh(user)
    return {"user_id": user.user_id, "full_name": user.full_name, "email": user.email,
            "birth_date": user.birth_date, "is_admin": user.is_admin, "is_active": user.is_active,
            "registration_date": user.registration_date}


@router.patch("/users/{user_id}")
async def update_user(
    user_id: int, payload: dict,
    admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db),
):
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found.")
    changes = {k: v for k, v in payload.items() if k in {"full_name", "email", "birth_date", "is_active", "is_admin"}}
    if "full_name" in changes:
        changes["full_name"] = str(changes["full_name"]).strip()
        if not changes["full_name"] or len(changes["full_name"]) > 255:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Name must contain 1 to 255 characters.")
    if "email" in changes:
        changes["email"] = str(changes["email"]).strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", changes["email"]):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Enter a valid email address.")
        existing = await db.scalar(select(User.user_id).where(func.lower(User.email) == changes["email"], User.user_id != user_id))
        if existing is not None:
            raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.")
    if "birth_date" in changes:
        try:
            changes["birth_date"] = date.fromisoformat(changes["birth_date"])
        except (TypeError, ValueError):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Enter a valid birth date.")
    if "is_admin" in changes and user.user_id == admin.user_id and not changes["is_admin"]:
        raise HTTPException(status.HTTP_409_CONFLICT, "You cannot remove your own administrator access.")
    if "is_active" in changes and user.user_id == admin.user_id and not changes["is_active"]:
        raise HTTPException(status.HTTP_409_CONFLICT, "You cannot deactivate your own account.")
    for key, value in changes.items():
        setattr(user, key, value)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Could not save these account changes.")
    await db.refresh(user)
    return {"user_id": user.user_id, "full_name": user.full_name, "email": user.email,
            "birth_date": user.birth_date, "is_admin": user.is_admin, "is_active": user.is_active,
            "registration_date": user.registration_date}


@router.patch("/trainers/{trainer_id}")
async def update_trainer_account(
    trainer_id: int, payload: dict, _: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db),
):
    trainer = await db.get(Trainer, trainer_id)
    if trainer is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Trainer not found.")
    for key in ("full_name", "email", "training_focus", "qualification_reference"):
        if key in payload:
            value = str(payload[key]).strip() if payload[key] is not None else None
            if key in ("full_name", "qualification_reference") and not value:
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"{key} cannot be blank.")
            if key == "email":
                value = value.lower() if value else None
                if value and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
                    raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Enter a valid email address.")
                if value and await db.scalar(select(User.user_id).where(func.lower(User.email) == value)):
                    raise HTTPException(status.HTTP_409_CONFLICT, "A member account already uses this email.")
                if value and await db.scalar(select(Trainer.trainer_id).where(func.lower(Trainer.email) == value, Trainer.trainer_id != trainer_id)):
                    raise HTTPException(status.HTTP_409_CONFLICT, "A trainer account already uses this email.")
            setattr(trainer, key, value)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "A trainer already uses this qualification reference.")
    return {"trainer_id": trainer.trainer_id, "full_name": trainer.full_name, "email": trainer.email,
            "training_focus": trainer.training_focus, "qualification_reference": trainer.qualification_reference,
            "is_active": bool(trainer.email and trainer.password_hash)}


@router.delete("/trainers/{trainer_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_trainer_account(
    trainer_id: int, _: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db),
):
    trainer = await db.get(Trainer, trainer_id)
    if trainer is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Trainer not found.")
    try:
        await db.delete(trainer)
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Trainer has linked records that prevent permanent deletion.")
    return None


@router.delete("/users/{user_id}")
async def deactivate_user(
    user_id: int, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db),
):
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found.")
    if user.user_id == admin.user_id:
        raise HTTPException(status.HTTP_409_CONFLICT, "You cannot deactivate your own account.")
    user.is_active = False
    await db.commit()
    return {"status": "deactivated", "user_id": user.user_id}


@router.delete("/users/{user_id}/permanent", status_code=status.HTTP_204_NO_CONTENT)
async def permanently_delete_user(
    user_id: int, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db),
):
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found.")
    if user.user_id == admin.user_id:
        raise HTTPException(status.HTTP_409_CONFLICT, "You cannot delete your own administrator account.")
    # These relations intentionally lack ON DELETE CASCADE so retain trainer audit rows,
    # while removing health/user-linked history and detaching reviewed applications.
    await db.execute(delete(AccessLog).where(AccessLog.user_id == user_id))
    await db.execute(update(TrainerApplication).where(TrainerApplication.reviewed_by_user_id == user_id).values(reviewed_by_user_id=None))
    await db.delete(user)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "This account still has linked records that prevent deletion.")
    return None


@router.get("/trainer-applications", response_model=list[TrainerApplicationResponse])
async def list_trainer_applications(
    _: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(TrainerApplication).where(TrainerApplication.status == "pending")
        .order_by(TrainerApplication.submitted_at.asc())
    )
    return result.scalars().all()


@router.get("/trainer-applications/{application_id}/documents/{document_id}")
async def get_application_document(
    application_id: int,
    document_id: str,
    _: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    application = await db.get(TrainerApplication, application_id)
    metadata = next((doc for doc in (application.documents if application else [])
                     if doc.get("document_id") == document_id), None)
    if metadata is None:
        raise HTTPException(404, "Document not found.")
    directory = settings.TRAINER_APPLICATIONS_DIR
    path = (directory / metadata["stored_name"]).resolve()
    if not path.is_file():
        directory = settings.LEGACY_TRAINER_APPLICATIONS_DIR
        path = (directory / metadata["stored_name"]).resolve()
    if path.parent != directory.resolve() or not path.is_file():
        raise HTTPException(404, "Document file is unavailable.")
    return FileResponse(path, media_type=metadata["content_type"], filename=metadata["filename"])


@router.post("/trainer-applications/{application_id}/approve", response_model=TrainerApplicationResponse)
async def approve_trainer_application(
    application_id: int,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    application = await db.get(TrainerApplication, application_id)
    if application is None or application.status != "pending":
        raise HTTPException(404, "Pending application not found.")
    existing = await db.execute(select(Trainer.trainer_id).where(
        (func.lower(Trainer.email) == application.email.lower()) |
        (func.lower(Trainer.qualification_reference) == application.qualification_reference.lower())
    ).limit(1))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(409, "A trainer account already uses this email or qualification reference.")
    if not application.password_hash:
        raise HTTPException(409, "Application has no password hash; the applicant must reapply.")
    db.add(Trainer(
        full_name=application.full_name,
        email=application.email,
        training_focus=application.training_focus,
        qualification_reference=application.qualification_reference,
        password_hash=application.password_hash,
    ))
    application.password_hash = None
    application.status = "approved"
    application.reviewed_at = datetime.now(timezone.utc)
    application.reviewed_by_user_id = admin.user_id
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "A trainer account was created concurrently; refresh the application list.")
    await db.refresh(application)
    return application


@router.post("/trainer-applications/{application_id}/reject", response_model=TrainerApplicationResponse)
async def reject_trainer_application(
    application_id: int,
    decision: ApplicationDecision,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    application = await db.get(TrainerApplication, application_id)
    if application is None or application.status != "pending":
        raise HTTPException(404, "Pending application not found.")
    application.status = "rejected"
    application.password_hash = None
    application.reviewed_at = datetime.now(timezone.utc)
    application.reviewed_by_user_id = admin.user_id
    application.rejection_reason = (decision.reason or "").strip()[:1000] or None
    await db.commit()
    await db.refresh(application)
    return application
