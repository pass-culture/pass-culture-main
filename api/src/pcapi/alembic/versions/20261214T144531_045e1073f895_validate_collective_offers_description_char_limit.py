"""Validate collective offer description length constraints."""

import sqlalchemy as sa
from alembic import op

from pcapi import settings


# pre/post deployment: post
# revision identifiers, used by Alembic.
revision = "045e1073f895"
down_revision = "776da91800cc"
branch_labels: tuple[str] | None = None
depends_on: list[str] | None = None


def upgrade() -> None:
    op.execute("SET SESSION statement_timeout='300s'")
    op.execute('ALTER TABLE "collective_offer" VALIDATE CONSTRAINT "collective_offer_description_constraint"')
    op.execute(
        'ALTER TABLE "collective_offer_template" VALIDATE CONSTRAINT "collective_offer_tmpl_description_constraint"'
    )
    op.execute(
        sa.text("SET SESSION statement_timeout=:statement_timeout").bindparams(
            statement_timeout=settings.DATABASE_STATEMENT_TIMEOUT,
        )
    )


def downgrade() -> None:
    # we are just validating constraints, nothing usefull in downgrade
    pass
