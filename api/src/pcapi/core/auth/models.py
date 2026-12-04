from __future__ import annotations  # to type models before their declaration

import typing

import sqlalchemy as sa
import sqlalchemy.orm as sa_orm
from sqlalchemy.dialects import postgresql
from sqlalchemy.ext.mutable import MutableDict

from pcapi.models import Model
from pcapi.models.pc_object import PcObject


if typing.TYPE_CHECKING:
    from pcapi.core.users.models import User


class SingleSignOn(PcObject, Model):
    __tablename__ = "single_sign_on"

    userId: sa_orm.Mapped[int] = sa_orm.mapped_column(
        sa.BigInteger, sa.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user: sa_orm.Mapped[User] = sa_orm.relationship("User", foreign_keys=[userId], back_populates="single_sign_ons")

    ssoProvider: sa_orm.Mapped[str] = sa_orm.mapped_column(sa.Text, nullable=False)
    ssoUserId: sa_orm.Mapped[str] = sa_orm.mapped_column(sa.Text, nullable=False)

    ssoExtraData: sa_orm.Mapped[MutableDict[str, str] | None] = sa_orm.mapped_column(
        postgresql.JSONB,
        nullable=True,
        default=None,
    )

    __table_args__ = (
        sa.UniqueConstraint(
            "ssoProvider",
            "userId",
            name="unique_user_per_sso_provider",
        ),
        sa.UniqueConstraint(
            "ssoProvider",
            "ssoUserId",
            name="unique_sso_user_per_sso_provider",
        ),
    )
