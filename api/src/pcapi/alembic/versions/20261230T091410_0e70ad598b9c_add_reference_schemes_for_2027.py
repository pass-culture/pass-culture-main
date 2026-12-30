"""Add 2027 reference schemes for invoices and debit notes"""

from alembic import op


# pre/post deployment: pre
# revision identifiers, used by Alembic.
revision = "0e70ad598b9c"
down_revision = "6942be91607f"
branch_labels: tuple[str] | None = None
depends_on: list[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        INSERT INTO reference_scheme (name, prefix, year, "nextNumber", "numberPadding")
        VALUES
            ('invoice.reference', 'F', 2027, 1, 7),
            ('debit_note.reference', 'A', 2027, 1, 7)
        ON CONFLICT (name, year) DO NOTHING
        """
    )


def downgrade() -> None:
    pass
