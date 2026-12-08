"""Make "email" nullable in "chronicle" table"""

import sqlalchemy as sa
from alembic import op


# pre/post deployment: pre
# revision identifiers, used by Alembic.
revision = "bd9fcf612189"
down_revision = "5ebdf02c1a13"
branch_labels: tuple[str] | None = None
depends_on: list[str] | None = None


def upgrade() -> None:
    op.alter_column("chronicle", "email", existing_type=sa.Text(), nullable=True)


def downgrade() -> None:
    pass
