from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import User
from app.models.trainer import Trainer
from app.models.trainer_access import TrainerAccess
from app.models.access_log import AccessLog
import logging

logger = logging.getLogger(__name__)

_bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Return the logged-in user from the `Authorization: Bearer <token>` header (401 otherwise)."""
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized
    user_id = decode_access_token(credentials.credentials, expected_role="member")
    if user_id is None:
        raise unauthorized
    user = await db.get(User, user_id)
    if user is None or not user.is_active:
        raise unauthorized
    return user


async def get_current_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Require both a signed admin-role token and the current DB admin flag."""
    unauthorized = HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Administrator access required.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized
    user_id = decode_access_token(credentials.credentials, expected_role="admin")
    if user_id is None:
        raise unauthorized
    user = await db.get(User, user_id)
    if user is None or not user.is_admin or not user.is_active:
        raise unauthorized
    return user


async def get_current_trainer(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: AsyncSession = Depends(get_db),
) -> Trainer:
    """Return the authenticated trainer from a role-scoped bearer token."""
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated as a trainer.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized
    trainer_id = decode_access_token(credentials.credentials, expected_role="trainer")
    if trainer_id is None:
        raise unauthorized
    trainer = await db.get(Trainer, trainer_id)
    if trainer is None or not trainer.email or not trainer.password_hash:
        raise unauthorized
    return trainer


async def get_verified_trainer(
    user_id: int,
    request: Request,
    trainer: Trainer = Depends(get_current_trainer),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Dependency that verifies a trainer has ACTIVE access to the member's data.
    Filters access_end > now() directly in SQL — cannot be bypassed by endpoint code.
    Returns dict with trainer_id and user_id.
    Raises HTTP 403 if access is expired or not found.
    """
    result = await db.execute(
        select(TrainerAccess).where(
            and_(
                TrainerAccess.trainer_id == trainer.trainer_id,
                TrainerAccess.user_id == user_id,
                TrainerAccess.access_end > func.current_date(),
                TrainerAccess.access_start <= func.current_date(),
            )
        )
    )
    access = result.scalar_one_or_none()
    if access is None:
        # Log the denied attempt
        if await db.get(User, user_id) is not None:
            db.add(AccessLog(trainer_id=trainer.trainer_id, user_id=user_id,
                             endpoint=request.url.path, result="DENIED"))
            await db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Trainer does not have active access to this member's data.",
        )
    return {"trainer_id": trainer.trainer_id, "user_id": user_id, "db": db}
