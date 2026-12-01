import sqlalchemy as sa
from sqlalchemy import case
from sqlalchemy import func
from sqlalchemy import select

from pcapi import settings
from pcapi.core.artist import models
from pcapi.core.offers import models as offers_models
from pcapi.models import db


def get_artist_search_eligibility_subquery() -> sa.ColumnElement[bool]:
    return sa.and_(
        sa.not_(models.Artist.is_blacklisted),
        models.Artist.app_search_score >= settings.ALGOLIA_ARTIST_MIN_APP_SEARCH_SCORE,
        sa.select(1)
        .select_from(models.ArtistProductLink)
        .join(offers_models.Product)
        .join(offers_models.Offer)
        .join(offers_models.Stock)
        .where(offers_models.Offer.is_eligible_for_search, models.ArtistProductLink.artist_id == models.Artist.id)
        .exists(),
    )


def get_filtered_artists_for_search(search_value: str) -> list[models.Artist]:
    lower_unaccent_name = func.lower(func.immutable_unaccent(models.Artist.name))
    lower_unaccent_search = func.lower(func.immutable_unaccent(search_value))

    priority = case(
        (lower_unaccent_name == lower_unaccent_search, 0),  # exact match
        else_=1,  # partial match
    )
    return (
        db.session.query(models.Artist)
        .filter(
            sa.not_(models.Artist.is_blacklisted),
            models.Artist.wikidata_id.is_not(None),
            func.immutable_unaccent(models.Artist.name).ilike(func.immutable_unaccent(f"%{search_value}%")),
        )
        .order_by(priority, models.Artist.pro_search_score.desc())
        .limit(4)
        .all()
    )


def get_artists_by_ids(artist_ids: list[str], by_app_search_score: bool = False) -> list[models.Artist]:
    """
    Fetch eligible artists by IDs, preserving no particular order (caller is responsible for ordering).

    Testing eligibility can be done by 2 ways:
        - by_app_search_score = True: search by app_search_score. If this score is zero, artist is not eligible
        - by_app_search_score = False: search by eligibility query. Legacy way

    app_search_score is still an experimental feature.
    """
    query = select(models.Artist).filter(models.Artist.id.in_(artist_ids))

    if by_app_search_score:
        query = query.filter(
            sa.not_(models.Artist.is_blacklisted),
            models.Artist.app_search_score > 0,
        )
    else:
        query = query.filter(get_artist_search_eligibility_subquery())

    results = db.session.execute(query).scalars()

    return list(results)


def get_artist_by_music_platform_id(platform: str, platform_id: str) -> models.Artist | None:
    platform_column = getattr(models.ArtistMusicPlatform, platform)

    query = (
        sa.select(models.Artist)
        .join(models.Artist.music_platform)
        .where(platform_column == platform_id, sa.not_(models.Artist.is_blacklisted))
    )
    return db.session.scalars(query).first()


def get_artist_by_id(artist_id: str) -> models.Artist | None:
    stmt = select(models.Artist).where(models.Artist.id == artist_id)

    return db.session.scalars(stmt).first()
