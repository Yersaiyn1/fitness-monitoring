"""Add active status for administrator-managed accounts."""

import sqlalchemy as sa
from alembic import op

revision = "0031_admin_user_management"
down_revision = "0030_member_achievements"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "Users",
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )


def downgrade() -> None:
    op.drop_column("Users", "is_active")
