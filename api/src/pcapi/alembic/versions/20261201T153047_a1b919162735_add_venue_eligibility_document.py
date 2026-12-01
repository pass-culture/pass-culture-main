"""Add venue_eligibility_document"""

import sqlalchemy as sa
from alembic import op

from pcapi.core.offerers.models import EligibilityDocument
from pcapi.core.offerers.models import EligibilityDocumentRefusalReason
from pcapi.core.offerers.models import EligibilityDocumentStatus
from pcapi.utils.db import MagicEnum


# pre/post deployment: pre
# revision identifiers, used by Alembic.
revision = "a1b919162735"
down_revision = "efa51817802f"
branch_labels: tuple[str] | None = None
depends_on: list[str] | None = None


def upgrade() -> None:
    op.create_table(
        "venue_eligibility_document",
        sa.Column("venueId", sa.BigInteger(), nullable=False),
        sa.Column("type", MagicEnum(EligibilityDocument), nullable=False),
        sa.Column("status", MagicEnum(EligibilityDocumentStatus), nullable=False),
        sa.Column("refusalReason", MagicEnum(EligibilityDocumentRefusalReason), nullable=True),
        sa.Column("name", sa.Text(), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("dateProvided", sa.DateTime(), nullable=True),
        sa.Column("dateRequested", sa.DateTime(), nullable=True),
        sa.Column("dateCreated", sa.DateTime(), nullable=False),
        sa.Column("dateUpdated", sa.DateTime(), nullable=False),
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.ForeignKeyConstraint(
            ["venueId"],
            ["venue.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_venue_eligibility_document_venueId"), "venue_eligibility_document", ["venueId"], unique=False
    )


def downgrade() -> None:
    with op.get_context().autocommit_block():
        op.drop_index(
            op.f("ix_venue_eligibility_document_venueId"),
            table_name="venue_eligibility_document",
            postgresql_concurrently=True,
            if_exists=True,
        )
    op.drop_table("venue_eligibility_document")
