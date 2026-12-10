from sqlalchemy import Integer, String, Date
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.db.base import Base


class User(Base):
    __tablename__ = "Users"

    user_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    birth_date: Mapped[object] = mapped_column(Date, nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    registration_date: Mapped[object] = mapped_column(
        Date, server_default=func.current_date(), nullable=True
    )
    # bcrypt hash (see app/core/security.py). NULL = account without a password (cannot log in).
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_admin: Mapped[bool] = mapped_column(default=False, nullable=False, server_default="false")
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False, server_default="true")
    daily_step_target: Mapped[int] = mapped_column(Integer, server_default="10000", nullable=False)
    weekly_workout_target: Mapped[int] = mapped_column(Integer, server_default="4", nullable=False)
    weekly_minute_target: Mapped[int] = mapped_column(Integer, server_default="150", nullable=False)
