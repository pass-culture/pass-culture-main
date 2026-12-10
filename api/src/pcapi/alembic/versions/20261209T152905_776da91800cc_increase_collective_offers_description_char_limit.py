"""Increase collective offer description length limit to 3000 characters."""

from alembic import op


# pre/post deployment: post
# revision identifiers, used by Alembic.
revision = "776da91800cc"
down_revision = "3f744bb45a12"
branch_labels: tuple[str] | None = None
depends_on: list[str] | None = None


def upgrade() -> None:
    # Existing rows already satisfy the stricter 1500-character constraints.
    op.drop_constraint("collective_offer_description_constraint", "collective_offer", type_="check")
    op.create_check_constraint(
        "collective_offer_description_constraint",
        "collective_offer",
        "length(description) <= 3000",
        postgresql_not_valid=True,
    )
    op.drop_constraint("collective_offer_tmpl_description_constraint", "collective_offer_template", type_="check")
    op.create_check_constraint(
        "collective_offer_tmpl_description_constraint",
        "collective_offer_template",
        "length(description) <= 3000",
        postgresql_not_valid=True,
    )


def downgrade() -> None:
    # To not block the downgrade, we don't recreate the old constraint
    pass
