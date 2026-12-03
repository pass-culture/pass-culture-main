"""Add venue_eligibility_document_file"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


# pre/post deployment: pre
# revision identifiers, used by Alembic.
revision = "5ebdf02c1a13"
down_revision = "a1b919162735"
branch_labels: tuple[str] | None = None
depends_on: list[str] | None = None


def upgrade() -> None:
    op.create_table(
        "venue_eligibility_document_file",
        sa.Column("documentId", sa.BigInteger(), nullable=False),
        sa.Column("objectId", sa.Text(), nullable=False),
        sa.Column("dateCreated", sa.DateTime(), nullable=False),
        sa.Column("dateDeleted", sa.DateTime(), nullable=True),
        sa.Column("metaData", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.ForeignKeyConstraint(
            ["documentId"],
            ["venue_eligibility_document.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_venue_eligibility_document_file_documentId"),
        "venue_eligibility_document_file",
        ["documentId"],
        unique=False,
    )


def downgrade() -> None:
    with op.get_context().autocommit_block():
        op.drop_index(
            op.f("ix_venue_eligibility_document_file_documentId"),
            table_name="venue_eligibility_document_file",
            postgresql_concurrently=True,
            if_exists=True,
        )
    op.drop_table("venue_eligibility_document_file")
