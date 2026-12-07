import datetime
import random
import string
from unittest.mock import patch

import pytest

from pcapi import settings as pcapi_settings
from pcapi.connectors import typeform
from pcapi.core import search
from pcapi.core.chronicles import api
from pcapi.core.chronicles import constants
from pcapi.core.chronicles import factories as chronicles_factories
from pcapi.core.chronicles import models
from pcapi.core.offers import factories as offers_factories
from pcapi.core.offers import models as offers_models
from pcapi.core.testing import assert_num_queries
from pcapi.core.users import factories as users_factories
from pcapi.models import db


def random_string(length: int = 20) -> str:
    return "".join(random.choices(string.ascii_lowercase, k=length))


@pytest.mark.usefixtures("db_session")
class AnonymizeUnlinkedChronicleTest:
    def test_anonymize_old_chronicle(self):
        chronicle = chronicles_factories.ChronicleFactory(
            email="personalemail@example.com",
            dateCreated=datetime.date.today() - datetime.timedelta(days=750),
        )

        api.anonymize_unlinked_chronicles()
        db.session.refresh(chronicle)

        assert chronicle.email == "anonymized_email@anonymized.passculture"

    def test_do_not_anonymize_new_chronicle(self):
        email = "personalemail@example.com"
        chronicle = chronicles_factories.ChronicleFactory(
            email=email,
            dateCreated=datetime.date.today() - datetime.timedelta(days=700),
        )

        api.anonymize_unlinked_chronicles()
        db.session.refresh(chronicle)

        assert chronicle.email == email

    def test_do_not_anonymize_chronicle_linked_to_user(self):
        email = "personalemail@example.com"
        chronicle = chronicles_factories.ChronicleFactory(
            user=users_factories.BeneficiaryFactory(),
            email=email,
            dateCreated=datetime.date.today() - datetime.timedelta(days=750),
        )

        api.anonymize_unlinked_chronicles()
        db.session.refresh(chronicle)

        assert chronicle.email == email


@pytest.mark.usefixtures("db_session")
class ImportBookClubChroniclesTest:
    def _get_api_result(self):
        return [
            typeform.TypeformResponse(
                response_id=random_string(),
                date_submitted=datetime.datetime(2024, 10, 24),
                phone_number=None,
                email="email@mail.test",
                answers=[
                    typeform.TypeformAnswer(
                        field_id=constants.BookClub.AGE_ID.value,
                        choice_id=None,
                        text="18",
                    ),
                    typeform.TypeformAnswer(
                        field_id=constants.BookClub.CITY_ID.value,
                        choice_id=None,
                        text="Paris",
                    ),
                    typeform.TypeformAnswer(
                        field_id=random_string(),
                        choice_id=None,
                        text="should be ignored",
                    ),
                    typeform.TypeformAnswer(
                        field_id=constants.BookClub.NAME_ID.value,
                        choice_id=None,
                        text="Bob",
                    ),
                    typeform.TypeformAnswer(
                        field_id=constants.BookClub.PRODUCT_IDENTIFIER_FIELD_ID.value,
                        choice_id=random_string(),
                        text="1235467890123",
                    ),
                    typeform.TypeformAnswer(
                        field_id=constants.BookClub.CHRONICLE_ID.value,
                        choice_id=None,
                        text=random_string(150),
                    ),
                    typeform.TypeformAnswer(
                        field_id=constants.BookClub.DIFFUSIBLE_PERSONAL_DATA_QUESTION_ID.value,
                        choice_id=constants.BookClub.DIFFUSIBLE_PERSONAL_DATA_ANSWER_ID.value,
                        text="oui",
                    ),
                    typeform.TypeformAnswer(
                        field_id=constants.BookClub.SOCIAL_MEDIA_QUESTION_ID.value,
                        choice_id=constants.BookClub.SOCIAL_MEDIA_ANSWER_ID.value,
                        text="oui",
                    ),
                ],
            ),
        ]

    def test_import_book_club_chronicles_with_old_chronicle(self):
        old_chronicle = chronicles_factories.ChronicleFactory()
        api_results = self._get_api_result()

        with patch("pcapi.core.chronicles.api.typeform.get_responses", return_value=api_results) as typeform_mock:
            api.import_book_club_chronicles()

            typeform_mock.assert_called_once_with(
                form_id=constants.BookClub.FORM_ID.value,
                num_results=pcapi_settings.TYPEFORM_IMPORT_CHUNK_SIZE,
                since=old_chronicle.dateCreated,
                sort="submitted_at,asc",
            )

        chronicle = db.session.query(models.Chronicle).order_by(models.Chronicle.id.desc()).first()
        assert chronicle.email == "email@mail.test"

    def test_import_book_club_chronicles_without_old_chronicle(self):
        api_results = self._get_api_result()

        with patch("pcapi.core.chronicles.api.typeform.get_responses", return_value=api_results) as typeform_mock:
            api.import_book_club_chronicles()

            typeform_mock.assert_called_once_with(
                form_id=constants.BookClub.FORM_ID.value,
                num_results=pcapi_settings.TYPEFORM_IMPORT_CHUNK_SIZE,
                since=None,
                sort="submitted_at,asc",
            )

        chronicle = db.session.query(models.Chronicle).order_by(models.Chronicle.id.desc()).first()
        assert chronicle.email == "email@mail.test"


@pytest.mark.usefixtures("db_session")
class SaveBookChroniclesTest:
    @pytest.mark.parametrize(
        "club_constants,club_type,product_identifier_type",
        [
            (constants.BookClub, models.ChronicleClubType.BOOK_CLUB, models.ChronicleProductIdentifierType.EAN),
            (constants.CineClub, models.ChronicleClubType.CINE_CLUB, models.ChronicleProductIdentifierType.ALLOCINE_ID),
            (constants.AlbumClub, models.ChronicleClubType.ALBUM_CLUB, models.ChronicleProductIdentifierType.EAN),
            (
                constants.ConcertClub,
                models.ChronicleClubType.CONCERT_CLUB,
                models.ChronicleProductIdentifierType.OFFER_ID,
            ),
            (constants.SceneClub, models.ChronicleClubType.SCENE_CLUB, models.ChronicleProductIdentifierType.OFFER_ID),
            (constants.MusicClub, models.ChronicleClubType.MUSIC_CLUB, models.ChronicleProductIdentifierType.OFFER_ID),
        ],
    )
    def test_save_chronicle_full(self, club_constants, club_type, product_identifier_type):
        identifier = "1234567890123"
        identifier_choice_id = random_string()
        form = typeform.TypeformResponse(
            response_id=random_string(),
            date_submitted=datetime.datetime(2024, 10, 24),
            phone_number=None,
            email="email@mail.test",
            answers=[
                typeform.TypeformAnswer(
                    field_id=random_string(),
                    choice_id=None,
                    text="should be ignored",
                ),
                typeform.TypeformAnswer(
                    field_id=club_constants.NAME_ID.value,
                    choice_id=None,
                    text="Bob",
                ),
                typeform.TypeformAnswer(
                    field_id=club_constants.PRODUCT_IDENTIFIER_FIELD_ID.value,
                    choice_id=identifier_choice_id,
                    text=f" title - {identifier}",
                ),
                typeform.TypeformAnswer(
                    field_id=club_constants.CHRONICLE_ID.value,
                    choice_id=None,
                    text="some random chronicle description",
                ),
                typeform.TypeformAnswer(
                    field_id=club_constants.DIFFUSIBLE_PERSONAL_DATA_QUESTION_ID.value,
                    choice_id=club_constants.DIFFUSIBLE_PERSONAL_DATA_ANSWER_ID.value,
                    text="oui",
                ),
                typeform.TypeformAnswer(
                    field_id=club_constants.SOCIAL_MEDIA_QUESTION_ID.value,
                    choice_id=club_constants.SOCIAL_MEDIA_ANSWER_ID.value,
                    text="oui",
                ),
            ],
        )
        if hasattr(club_constants, "AGE_ID"):
            form.answers.append(
                typeform.TypeformAnswer(
                    field_id=club_constants.AGE_ID.value,
                    choice_id=None,
                    text="18",
                )
            )
        if hasattr(club_constants, "CITY_ID"):
            form.answers.append(
                typeform.TypeformAnswer(
                    field_id=club_constants.CITY_ID.value,
                    choice_id=None,
                    text="Paris",
                ),
            )

        api.save_chronicle(
            form=form,
            club_constants=club_constants,
            club_type=club_type,
            product_identifier_type=product_identifier_type,
        )

        chronicle = db.session.query(models.Chronicle).first()
        assert chronicle.age == (18 if hasattr(club_constants, "AGE_ID") else None)
        assert chronicle.city == ("Paris" if hasattr(club_constants, "CITY_ID") else None)
        assert chronicle.firstName == "Bob"
        assert chronicle.productIdentifier == identifier
        assert chronicle.productIdentifierType == product_identifier_type
        assert chronicle.identifierChoiceId == identifier_choice_id
        assert chronicle.content == "some random chronicle description"
        assert chronicle.isIdentityDiffusible
        assert chronicle.isSocialMediaDiffusible
        assert not chronicle.isActive
        assert chronicle.externalId == form.response_id
        assert chronicle.userId is None
        assert chronicle.clubType == club_type

    @pytest.mark.parametrize(
        "club_constants,club_type,product_identifier_type",
        [
            (constants.BookClub, models.ChronicleClubType.BOOK_CLUB, models.ChronicleProductIdentifierType.EAN),
            (constants.CineClub, models.ChronicleClubType.CINE_CLUB, models.ChronicleProductIdentifierType.ALLOCINE_ID),
            (constants.AlbumClub, models.ChronicleClubType.ALBUM_CLUB, models.ChronicleProductIdentifierType.EAN),
            (
                constants.ConcertClub,
                models.ChronicleClubType.CONCERT_CLUB,
                models.ChronicleProductIdentifierType.OFFER_ID,
            ),
            (constants.SceneClub, models.ChronicleClubType.SCENE_CLUB, models.ChronicleProductIdentifierType.OFFER_ID),
            (constants.MusicClub, models.ChronicleClubType.MUSIC_CLUB, models.ChronicleProductIdentifierType.OFFER_ID),
        ],
    )
    def test_save_chronicle_empty(self, club_constants, club_type, product_identifier_type):
        identifier = "1234567890123"
        identifier_choice_id = random_string()
        form = typeform.TypeformResponse(
            response_id=random_string(),
            date_submitted=datetime.datetime(2024, 10, 24),
            phone_number=None,
            email="email@mail.test",
            answers=[
                typeform.TypeformAnswer(
                    field_id=club_constants.PRODUCT_IDENTIFIER_FIELD_ID.value,
                    choice_id=identifier_choice_id,
                    text=f" title - {identifier}",
                ),
                typeform.TypeformAnswer(
                    field_id=club_constants.CHRONICLE_ID.value,
                    choice_id=None,
                    text="some random chronicle description",
                ),
            ],
        )

        api.save_chronicle(
            form=form,
            club_constants=club_constants,
            club_type=club_type,
            product_identifier_type=product_identifier_type,
        )

        chronicle = db.session.query(models.Chronicle).first()
        assert chronicle.age is None
        assert chronicle.city is None
        assert chronicle.firstName is None
        assert chronicle.productIdentifier == identifier
        assert chronicle.productIdentifierType == product_identifier_type
        assert chronicle.identifierChoiceId == identifier_choice_id
        assert chronicle.content == "some random chronicle description"
        assert not chronicle.isIdentityDiffusible
        assert not chronicle.isSocialMediaDiffusible
        assert not chronicle.isActive
        assert chronicle.externalId == form.response_id
        assert chronicle.userId is None
        assert chronicle.clubType == club_type

    @patch("pcapi.core.search.async_index_offer_ids")
    def test_request_offers_indexation_on_commit(self, mock_async_index_offer_ids):
        related_offer = offers_factories.OfferFactory(
            id=123456
        )  # offer id must have >=6 digits to be matched as a product identifier

        form = typeform.TypeformResponse(
            response_id=random_string(),
            date_submitted=datetime.datetime(2024, 10, 24),
            email="email@mail.test",
            answers=[
                typeform.TypeformAnswer(
                    field_id=constants.BookClub.PRODUCT_IDENTIFIER_FIELD_ID.value,
                    choice_id=random_string(),
                    text=f"title - {related_offer.id}",
                ),
                typeform.TypeformAnswer(
                    field_id=constants.BookClub.CHRONICLE_ID.value,
                    choice_id=None,
                    text="some random chronicle description",
                ),
            ],
        )

        api.save_chronicle(
            form=form,
            club_constants=constants.BookClub,
            club_type=models.ChronicleClubType.BOOK_CLUB,
            product_identifier_type=models.ChronicleProductIdentifierType.OFFER_ID,
        )

        mock_async_index_offer_ids.assert_called_with(
            [related_offer.id], reason=search.IndexationReason.CHRONICLE_CREATION
        )

    @patch("pcapi.core.search.async_index_offer_ids")
    def test_request_product_offers_indexation_on_commit(self, mock_async_index_offer_ids):
        identifier = "1234567890123"
        related_product = offers_factories.ProductFactory(ean=identifier)
        related_offer = offers_factories.OfferFactory(product=related_product)

        form = typeform.TypeformResponse(
            response_id=random_string(),
            date_submitted=datetime.datetime(2024, 10, 24),
            email="email@mail.test",
            answers=[
                typeform.TypeformAnswer(
                    field_id=constants.BookClub.PRODUCT_IDENTIFIER_FIELD_ID.value,
                    choice_id=random_string(),
                    text=f"title - {identifier}",
                ),
                typeform.TypeformAnswer(
                    field_id=constants.BookClub.CHRONICLE_ID.value,
                    choice_id=None,
                    text="some random chronicle description",
                ),
            ],
        )

        api.save_chronicle(
            form=form,
            club_constants=constants.BookClub,
            club_type=models.ChronicleClubType.BOOK_CLUB,
            product_identifier_type=models.ChronicleProductIdentifierType.EAN,
        )

        mock_async_index_offer_ids.assert_called_with(
            [related_offer.id], reason=search.IndexationReason.CHRONICLE_CREATION
        )

    def test_save_chronicle_with_previous_products(self):
        identifier = "1234567890123"
        ean_choice_id = random_string()
        related_product = offers_factories.ProductFactory(ean=identifier)
        unrelated_product = offers_factories.ProductFactory()

        old_chronicle = chronicles_factories.ChronicleFactory(
            productIdentifier=identifier,
            productIdentifierType=models.ChronicleProductIdentifierType.EAN,
            identifierChoiceId=ean_choice_id,
            products=[related_product, unrelated_product],
        )

        form = typeform.TypeformResponse(
            response_id=random_string(),
            date_submitted=datetime.datetime(2024, 10, 24),
            phone_number=None,
            email="email@mail.test",
            answers=[
                typeform.TypeformAnswer(
                    field_id=constants.BookClub.PRODUCT_IDENTIFIER_FIELD_ID.value,
                    choice_id=ean_choice_id,
                    text=identifier,
                ),
                typeform.TypeformAnswer(
                    field_id=constants.BookClub.CHRONICLE_ID.value,
                    choice_id=None,
                    text="some random chronicle description",
                ),
            ],
        )

        api.save_chronicle(
            form=form,
            club_constants=constants.BookClub,
            club_type=models.ChronicleClubType.BOOK_CLUB,
            product_identifier_type=models.ChronicleProductIdentifierType.EAN,
        )

        chronicle = db.session.query(models.Chronicle).filter(models.Chronicle.id != old_chronicle.id).first()
        assert len(chronicle.products) == 2
        assert related_product in chronicle.products
        assert unrelated_product in chronicle.products

    def test_do_not_save_chronicle_without_email(self):
        form = typeform.TypeformResponse(
            response_id=random_string(),
            date_submitted=datetime.datetime(2024, 10, 24),
            phone_number=None,
            email=None,
            answers=[
                typeform.TypeformAnswer(
                    field_id=constants.BookClub.PRODUCT_IDENTIFIER_FIELD_ID.value,
                    choice_id=random_string(),
                    text="1234567890123",
                ),
                typeform.TypeformAnswer(
                    field_id=constants.BookClub.CHRONICLE_ID.value,
                    choice_id=None,
                    text="some random chronicle description",
                ),
            ],
        )

        api.save_chronicle(
            form=form,
            club_constants=constants.BookClub,
            club_type=models.ChronicleClubType.BOOK_CLUB,
            product_identifier_type=models.ChronicleProductIdentifierType.EAN,
        )

        assert db.session.query(models.Chronicle).count() == 0

    def test_save_chronicle_without_content(self):
        form = typeform.TypeformResponse(
            response_id=random_string(),
            date_submitted=datetime.datetime(2024, 10, 24),
            phone_number=None,
            email="email@mail.test",
            answers=[
                typeform.TypeformAnswer(
                    field_id=constants.BookClub.PRODUCT_IDENTIFIER_FIELD_ID.value,
                    choice_id=random_string(),
                    text="1234567890123",
                ),
            ],
        )

        api.save_chronicle(
            form=form,
            club_constants=constants.BookClub,
            club_type=models.ChronicleClubType.BOOK_CLUB,
            product_identifier_type=models.ChronicleProductIdentifierType.EAN,
        )

        assert db.session.query(models.Chronicle).count() == 0

    def test_save_chronicle_without_product_identifier(self):
        form = typeform.TypeformResponse(
            response_id=random_string(),
            date_submitted=datetime.datetime(2024, 10, 24),
            phone_number=None,
            email="email@mail.test",
            answers=[
                typeform.TypeformAnswer(
                    field_id=constants.BookClub.CHRONICLE_ID.value,
                    choice_id=None,
                    text="some random chronicle description",
                ),
            ],
        )

        api.save_chronicle(
            form=form,
            club_constants=constants.BookClub,
            club_type=models.ChronicleClubType.BOOK_CLUB,
            product_identifier_type=models.ChronicleProductIdentifierType.EAN,
        )

        assert db.session.query(models.Chronicle).count() == 0

    def test_save_chronicle_link_to_user(self):
        user = users_factories.UserFactory(
            email="email@mail.test",
        )
        form = typeform.TypeformResponse(
            response_id=random_string(),
            date_submitted=datetime.datetime(2024, 10, 24),
            phone_number=None,
            email="email@mail.test",
            answers=[
                typeform.TypeformAnswer(
                    field_id=constants.BookClub.PRODUCT_IDENTIFIER_FIELD_ID.value,
                    choice_id=random_string(),
                    text="1234567890123",
                ),
                typeform.TypeformAnswer(
                    field_id=constants.BookClub.CHRONICLE_ID.value,
                    choice_id=None,
                    text="some random chronicle description",
                ),
            ],
        )

        api.save_chronicle(
            form=form,
            club_constants=constants.BookClub,
            club_type=models.ChronicleClubType.BOOK_CLUB,
            product_identifier_type=models.ChronicleProductIdentifierType.EAN,
        )

        chronicle = db.session.query(models.Chronicle).first()
        assert chronicle.userId == user.id

    def test_save_book_club_chronicle_link_to_product(self):
        product = offers_factories.ProductFactory(
            ean="1234567890123",
        )
        form = typeform.TypeformResponse(
            response_id=random_string(),
            date_submitted=datetime.datetime(2024, 10, 24),
            phone_number=None,
            email="email@mail.test",
            answers=[
                typeform.TypeformAnswer(
                    field_id=constants.BookClub.PRODUCT_IDENTIFIER_FIELD_ID.value,
                    choice_id=random_string(),
                    text="1234567890123",
                ),
                typeform.TypeformAnswer(
                    field_id=constants.BookClub.CHRONICLE_ID.value,
                    choice_id=None,
                    text="some random chronicle description",
                ),
            ],
        )

        api.save_chronicle(
            form=form,
            club_constants=constants.BookClub,
            club_type=models.ChronicleClubType.BOOK_CLUB,
            product_identifier_type=models.ChronicleProductIdentifierType.EAN,
        )

        chronicle = db.session.query(models.Chronicle).first()

        assert chronicle.products == [product]

    def test_save_chronicle_already_saved(self):
        old_chronicle = chronicles_factories.ChronicleFactory()
        ean = "1234567890123"
        ean_choice_id = random_string()
        form = typeform.TypeformResponse(
            response_id=old_chronicle.externalId,
            date_submitted=datetime.datetime(2024, 10, 24),
            phone_number=None,
            email="email@mail.test",
            answers=[
                typeform.TypeformAnswer(
                    field_id=constants.BookClub.PRODUCT_IDENTIFIER_FIELD_ID.value,
                    choice_id=ean_choice_id,
                    text=ean,
                ),
                typeform.TypeformAnswer(
                    field_id=constants.BookClub.CHRONICLE_ID.value,
                    choice_id=None,
                    text="some random chronicle description",
                ),
            ],
        )

        api.save_chronicle(
            form=form,
            club_constants=constants.BookClub,
            club_type=models.ChronicleClubType.BOOK_CLUB,
            product_identifier_type=models.ChronicleProductIdentifierType.EAN,
        )

        chronicles = db.session.query(models.Chronicle).all()
        assert len(chronicles) == 1
        assert chronicles[0].id == old_chronicle.id

    def test_save_chronicle_with_offers(self):
        ean = "1234567890123"
        ean_choice_id = random_string()
        offer = offers_factories.OfferFactory()
        old_chronicle = chronicles_factories.ChronicleFactory(
            offers=[offer], productIdentifier=ean, productIdentifierType=models.ChronicleProductIdentifierType.EAN
        )
        form = typeform.TypeformResponse(
            response_id=random_string(),
            date_submitted=datetime.datetime(2024, 10, 24),
            phone_number=None,
            email="email@mail.test",
            answers=[
                typeform.TypeformAnswer(
                    field_id=constants.BookClub.PRODUCT_IDENTIFIER_FIELD_ID.value,
                    choice_id=ean_choice_id,
                    text=ean,
                ),
                typeform.TypeformAnswer(
                    field_id=constants.BookClub.CHRONICLE_ID.value,
                    choice_id=None,
                    text="some random chronicle description",
                ),
            ],
        )

        api.save_chronicle(
            form=form,
            club_constants=constants.BookClub,
            club_type=models.ChronicleClubType.BOOK_CLUB,
            product_identifier_type=models.ChronicleProductIdentifierType.EAN,
        )

        chronicle = db.session.query(models.Chronicle).filter(models.Chronicle.id != old_chronicle.id).one()
        assert chronicle.offers == [offer]

    @pytest.mark.parametrize(
        "club_constants,club_type,product_identifier_type",
        [
            (constants.BookClub, models.ChronicleClubType.BOOK_CLUB, models.ChronicleProductIdentifierType.EAN),
            (constants.CineClub, models.ChronicleClubType.CINE_CLUB, models.ChronicleProductIdentifierType.ALLOCINE_ID),
            (constants.SceneClub, models.ChronicleClubType.SCENE_CLUB, models.ChronicleProductIdentifierType.OFFER_ID),
            (constants.MusicClub, models.ChronicleClubType.MUSIC_CLUB, models.ChronicleProductIdentifierType.OFFER_ID),
        ],
    )
    def test_save_chronicle_with_other_choice(self, club_constants, club_type, product_identifier_type):
        old_chronicle = chronicles_factories.ChronicleFactory(
            productIdentifier=None,
            providedTitle="Some title",
            productIdentifierType=product_identifier_type,
            products=[offers_factories.ProductFactory()],
            offers=[offers_factories.OfferFactory()],
        )
        form = typeform.TypeformResponse(
            response_id=random_string(),
            date_submitted=datetime.datetime(2024, 10, 24),
            phone_number=None,
            email="email@mail.test",
            answers=[
                typeform.TypeformAnswer(
                    field_id=club_constants.PRODUCT_IDENTIFIER_FIELD_ID.value,
                    choice_id="other",
                    other_text="Some title - 1234567890123",
                ),
                typeform.TypeformAnswer(
                    field_id=club_constants.CHRONICLE_ID.value,
                    choice_id=None,
                    text="some random chronicle description",
                ),
            ],
        )

        api.save_chronicle(
            form=form,
            club_constants=club_constants,
            club_type=club_type,
            product_identifier_type=product_identifier_type,
        )

        chronicle = db.session.query(models.Chronicle).filter(models.Chronicle.id != old_chronicle.id).one()
        assert chronicle.productIdentifier is None
        assert chronicle.productIdentifierType == product_identifier_type
        assert chronicle.providedTitle == "Some title - 1234567890123"
        assert chronicle.identifierChoiceId is None
        assert chronicle.content == "some random chronicle description"
        assert chronicle.clubType == club_type
        assert chronicle.products == []
        assert chronicle.offers == []

    @pytest.mark.parametrize(
        "club_constants,club_type,product_identifier_type",
        [
            (constants.AlbumClub, models.ChronicleClubType.ALBUM_CLUB, models.ChronicleProductIdentifierType.EAN),
            (
                constants.ConcertClub,
                models.ChronicleClubType.CONCERT_CLUB,
                models.ChronicleProductIdentifierType.OFFER_ID,
            ),
        ],
    )
    def test_do_not_save_chronicle_with_other_choice(self, club_constants, club_type, product_identifier_type):
        form = typeform.TypeformResponse(
            response_id=random_string(),
            date_submitted=datetime.datetime(2024, 10, 24),
            phone_number=None,
            email="email@mail.test",
            answers=[
                typeform.TypeformAnswer(
                    field_id=club_constants.PRODUCT_IDENTIFIER_FIELD_ID.value,
                    choice_id="other",
                    other_text="Some title",
                ),
                typeform.TypeformAnswer(
                    field_id=club_constants.CHRONICLE_ID.value,
                    choice_id=None,
                    text="some random chronicle description",
                ),
            ],
        )

        api.save_chronicle(
            form=form,
            club_constants=club_constants,
            club_type=club_type,
            product_identifier_type=product_identifier_type,
        )

        assert db.session.query(models.Chronicle).count() == 0

    @pytest.mark.parametrize("other_text", [None, ""])
    def test_do_not_save_chronicle_with_empty_other_choice(self, other_text):
        form = typeform.TypeformResponse(
            response_id=random_string(),
            date_submitted=datetime.datetime(2024, 10, 24),
            phone_number=None,
            email="email@mail.test",
            answers=[
                typeform.TypeformAnswer(
                    field_id=constants.BookClub.PRODUCT_IDENTIFIER_FIELD_ID.value,
                    choice_id="other",
                    other_text=other_text,
                ),
                typeform.TypeformAnswer(
                    field_id=constants.BookClub.CHRONICLE_ID.value,
                    choice_id=None,
                    text="some random chronicle description",
                ),
            ],
        )

        api.save_chronicle(
            form=form,
            club_constants=constants.BookClub,
            club_type=models.ChronicleClubType.BOOK_CLUB,
            product_identifier_type=models.ChronicleProductIdentifierType.EAN,
        )

        assert db.session.query(models.Chronicle).count() == 0


@pytest.mark.usefixtures("db_session")
class ExtractEanTest:
    @pytest.mark.parametrize(
        "text,result",
        [
            ("book title - 1234567890123 - december", "1234567890123"),
            ("1234567890123 - december", "1234567890123"),
            ("book title - 1234567890123", "1234567890123"),
            ("book title 2024 - 1234567890123 - december", "1234567890123"),
            ("book title 2024", None),
            ("book title", None),
            ("", None),
        ],
    )
    def test_extract_ean(self, text, result):
        choice_id = random_string()
        form = typeform.TypeformAnswer(
            field_id=constants.BookClub.PRODUCT_IDENTIFIER_FIELD_ID.value,
            choice_id=choice_id,
            text=text,
        )

        assert api._extract_ean(form) == result

    def test_choice_in_db(self):
        ean = "1234567890123"
        choice_id = random_string()
        form = typeform.TypeformAnswer(
            field_id=constants.BookClub.PRODUCT_IDENTIFIER_FIELD_ID.value,
            choice_id=choice_id,
            text="nothing to see here",
        )
        chronicles_factories.ChronicleFactory(productIdentifier=ean, identifierChoiceId=choice_id)

        result = api._extract_ean(form)

        assert result == ean

    def test_choice_in_db_ignores_chronicle_without_product_identifier(self):
        ean = "1234567890123"
        choice_id = random_string()
        form = typeform.TypeformAnswer(
            field_id=constants.BookClub.PRODUCT_IDENTIFIER_FIELD_ID.value,
            choice_id=choice_id,
            text="nothing to see here",
        )
        chronicles_factories.ChronicleFactory(
            productIdentifier=None, providedTitle="Some title", identifierChoiceId=choice_id
        )
        chronicles_factories.ChronicleFactory(productIdentifier=ean, identifierChoiceId=choice_id)

        result = api._extract_ean(form)

        assert result == ean


@pytest.mark.usefixtures("db_session")
class ImportCineClubChroniclesTest:
    def _get_api_result(self):
        return [
            typeform.TypeformResponse(
                response_id=random_string(),
                date_submitted=datetime.datetime(2024, 10, 24),
                phone_number=None,
                email="email@mail.test",
                answers=[
                    typeform.TypeformAnswer(
                        field_id=random_string(),
                        choice_id=None,
                        text="should be ignored",
                    ),
                    typeform.TypeformAnswer(
                        field_id=constants.CineClub.NAME_ID.value,
                        choice_id=None,
                        text="Bob",
                    ),
                    typeform.TypeformAnswer(
                        field_id=constants.CineClub.PRODUCT_IDENTIFIER_FIELD_ID.value,
                        choice_id=random_string(),
                        text="Movie Title - 285223 (sort le 11 juin)",
                    ),
                    typeform.TypeformAnswer(
                        field_id=constants.CineClub.CHRONICLE_ID.value,
                        choice_id=None,
                        text=random_string(150),
                    ),
                    typeform.TypeformAnswer(
                        field_id=constants.CineClub.DIFFUSIBLE_PERSONAL_DATA_QUESTION_ID.value,
                        choice_id=constants.CineClub.DIFFUSIBLE_PERSONAL_DATA_ANSWER_ID.value,
                        text="oui",
                    ),
                    typeform.TypeformAnswer(
                        field_id=constants.CineClub.SOCIAL_MEDIA_QUESTION_ID.value,
                        choice_id=constants.CineClub.SOCIAL_MEDIA_ANSWER_ID.value,
                        text="oui",
                    ),
                ],
            ),
        ]

    def test_import_cine_club_chronicles_with_old_chronicle(self):
        old_chronicle = chronicles_factories.ChronicleFactory(
            clubType=models.ChronicleClubType.CINE_CLUB,
            productIdentifierType=models.ChronicleProductIdentifierType.ALLOCINE_ID,
        )
        api_results = self._get_api_result()

        with patch("pcapi.core.chronicles.api.typeform.get_responses", return_value=api_results) as typeform_mock:
            api.import_cine_club_chronicles()

            typeform_mock.assert_called_once_with(
                form_id=constants.CineClub.FORM_ID.value,
                num_results=pcapi_settings.TYPEFORM_IMPORT_CHUNK_SIZE,
                since=old_chronicle.dateCreated,
                sort="submitted_at,asc",
            )

        chronicle = db.session.query(models.Chronicle).order_by(models.Chronicle.id.desc()).first()
        assert chronicle.email == "email@mail.test"

    def test_import_cine_club_chronicles_without_old_chronicle(self):
        api_results = self._get_api_result()

        with patch("pcapi.core.chronicles.api.typeform.get_responses", return_value=api_results) as typeform_mock:
            api.import_cine_club_chronicles()

            typeform_mock.assert_called_once_with(
                form_id=constants.CineClub.FORM_ID.value,
                num_results=pcapi_settings.TYPEFORM_IMPORT_CHUNK_SIZE,
                since=None,
                sort="submitted_at,asc",
            )

        chronicle = db.session.query(models.Chronicle).order_by(models.Chronicle.id.desc()).first()
        assert chronicle.email == "email@mail.test"


@pytest.mark.usefixtures("db_session")
class ImportMusicClubChroniclesTest:
    def _get_api_result(self):
        return [
            typeform.TypeformResponse(
                response_id=random_string(),
                date_submitted=datetime.datetime(2024, 10, 24),
                phone_number=None,
                email="email@mail.test",
                answers=[
                    typeform.TypeformAnswer(
                        field_id=random_string(),
                        choice_id=None,
                        text="should be ignored",
                    ),
                    typeform.TypeformAnswer(
                        field_id=constants.MusicClub.NAME_ID.value,
                        choice_id=None,
                        text="Bob",
                    ),
                    typeform.TypeformAnswer(
                        field_id=constants.MusicClub.PRODUCT_IDENTIFIER_FIELD_ID.value,
                        choice_id=random_string(),
                        text="Concert title - 123456",
                    ),
                    typeform.TypeformAnswer(
                        field_id=constants.MusicClub.CHRONICLE_ID.value,
                        choice_id=None,
                        text=random_string(150),
                    ),
                    typeform.TypeformAnswer(
                        field_id=constants.MusicClub.DIFFUSIBLE_PERSONAL_DATA_QUESTION_ID.value,
                        choice_id=constants.MusicClub.DIFFUSIBLE_PERSONAL_DATA_ANSWER_ID.value,
                        text="oui",
                    ),
                    typeform.TypeformAnswer(
                        field_id=constants.MusicClub.SOCIAL_MEDIA_QUESTION_ID.value,
                        choice_id=constants.MusicClub.SOCIAL_MEDIA_ANSWER_ID.value,
                        text="oui",
                    ),
                ],
            ),
        ]

    def test_import_music_club_chronicles_with_old_chronicle(self):
        old_chronicle = chronicles_factories.ChronicleFactory(
            clubType=models.ChronicleClubType.MUSIC_CLUB,
            productIdentifierType=models.ChronicleProductIdentifierType.OFFER_ID,
        )
        api_results = self._get_api_result()

        with patch("pcapi.core.chronicles.api.typeform.get_responses", return_value=api_results) as typeform_mock:
            api.import_music_club_chronicles()

            typeform_mock.assert_called_once_with(
                form_id="Yby7LqxM",
                num_results=pcapi_settings.TYPEFORM_IMPORT_CHUNK_SIZE,
                since=old_chronicle.dateCreated,
                sort="submitted_at,asc",
            )

        chronicle = db.session.query(models.Chronicle).order_by(models.Chronicle.id.desc()).first()
        assert chronicle.email == "email@mail.test"
        assert chronicle.clubType == models.ChronicleClubType.MUSIC_CLUB
        assert chronicle.productIdentifierType == models.ChronicleProductIdentifierType.OFFER_ID
        assert chronicle.productIdentifier == "123456"

    def test_import_music_club_chronicles_without_old_music_club_chronicle(self):
        chronicles_factories.ChronicleFactory(clubType=models.ChronicleClubType.ALBUM_CLUB)
        chronicles_factories.ChronicleFactory(
            clubType=models.ChronicleClubType.CONCERT_CLUB,
            productIdentifierType=models.ChronicleProductIdentifierType.OFFER_ID,
        )
        api_results = self._get_api_result()

        with patch("pcapi.core.chronicles.api.typeform.get_responses", return_value=api_results) as typeform_mock:
            api.import_music_club_chronicles()

            typeform_mock.assert_called_once_with(
                form_id="Yby7LqxM",
                num_results=pcapi_settings.TYPEFORM_IMPORT_CHUNK_SIZE,
                since=None,
                sort="submitted_at,asc",
            )

        chronicle = db.session.query(models.Chronicle).order_by(models.Chronicle.id.desc()).first()
        assert chronicle.email == "email@mail.test"
        assert chronicle.clubType == models.ChronicleClubType.MUSIC_CLUB


@pytest.mark.usefixtures("db_session")
class ExtractAllocineIdTest:
    @pytest.mark.parametrize(
        "text,result",
        [
            ("book title - 1000013371 - (sort le 18 juin)", "1000013371"),
            ("book title - 1000013371", "1000013371"),
            ("book title987654321 - 1000013371 - december", "1000013371"),
            ("book title 5000013371 - 1000013371 - december", "1000013371"),
            ("book title 5000013371", None),
            ("book title", None),
            ("", None),
        ],
    )
    def test_extract_allocine_id(self, text, result):
        choice_id = random_string()
        form = typeform.TypeformAnswer(
            field_id=constants.CineClub.PRODUCT_IDENTIFIER_FIELD_ID.value,
            choice_id=choice_id,
            text=text,
        )

        assert api._extract_allocine_id(form) == result

    def test_choice_in_db(self):
        allocine_id = "1000013371"
        choice_id = random_string()
        form = typeform.TypeformAnswer(
            field_id=constants.CineClub.PRODUCT_IDENTIFIER_FIELD_ID.value,
            choice_id=choice_id,
            text="nothing to see here",
        )
        chronicles_factories.ChronicleFactory(productIdentifier=allocine_id, identifierChoiceId=choice_id)

        result = api._extract_allocine_id(form)

        assert result == allocine_id

    def test_choice_in_db_ignores_chronicle_without_product_identifier(self):
        allocine_id = "1000013371"
        choice_id = random_string()
        form = typeform.TypeformAnswer(
            field_id=constants.CineClub.PRODUCT_IDENTIFIER_FIELD_ID.value,
            choice_id=choice_id,
            text="nothing to see here",
        )
        chronicles_factories.ChronicleFactory(
            productIdentifier=None, providedTitle="Some title", identifierChoiceId=choice_id
        )
        chronicles_factories.ChronicleFactory(productIdentifier=allocine_id, identifierChoiceId=choice_id)

        result = api._extract_allocine_id(form)

        assert result == allocine_id


@pytest.mark.usefixtures("db_session")
class ExtractOfferIdTest:
    @pytest.mark.parametrize(
        "text,result",
        [
            ("book title - 1234567890123 - december", "1234567890123"),
            ("1234567890123 - december", "1234567890123"),
            ("book title - 1234567890123", "1234567890123"),
            ("book title987654321 - 1234567890123 - december", "1234567890123"),
            ("book title 2024 - 1234567890123 - december", "1234567890123"),
            ("book title 2024", None),
            ("book title", None),
            ("", None),
        ],
    )
    def test_extract_offer_id(self, text, result):
        choice_id = random_string()
        form = typeform.TypeformAnswer(
            field_id=constants.BookClub.PRODUCT_IDENTIFIER_FIELD_ID.value,
            choice_id=choice_id,
            text=text,
        )

        assert api._extract_offer_id(form) == result

    def test_choice_in_db(self):
        offer_id = "1234567890123"
        choice_id = random_string()
        form = typeform.TypeformAnswer(
            field_id=constants.BookClub.PRODUCT_IDENTIFIER_FIELD_ID.value,
            choice_id=choice_id,
            text="nothing to see here",
        )
        chronicles_factories.ChronicleFactory(productIdentifier=offer_id, identifierChoiceId=choice_id)

        result = api._extract_offer_id(form)

        assert result == offer_id

    def test_choice_in_db_ignores_chronicle_without_product_identifier(self):
        offer_id = "1234567890123"
        choice_id = random_string()
        form = typeform.TypeformAnswer(
            field_id=constants.BookClub.PRODUCT_IDENTIFIER_FIELD_ID.value,
            choice_id=choice_id,
            text="nothing to see here",
        )
        chronicles_factories.ChronicleFactory(
            productIdentifier=None, providedTitle="Some title", identifierChoiceId=choice_id
        )
        chronicles_factories.ChronicleFactory(productIdentifier=offer_id, identifierChoiceId=choice_id)

        result = api._extract_offer_id(form)

        assert result == offer_id


@pytest.mark.usefixtures("db_session")
class GetOfferPublishedChroniclesTest:
    def test_limit_keeps_latest_chronicles(self):
        offer = offers_factories.OfferFactory()
        chronicles = chronicles_factories.ChronicleFactory.create_batch(
            4, offers=[offer], isActive=True, isSocialMediaDiffusible=True
        )

        result = api.get_offer_published_chronicles(offer, limit=2)

        assert [chronicle.id for chronicle in result] == [chronicles[3].id, chronicles[2].id]

    def test_without_limit_returns_all_chronicles(self):
        offer = offers_factories.OfferFactory()
        chronicles_factories.ChronicleFactory.create_batch(
            4, offers=[offer], isActive=True, isSocialMediaDiffusible=True
        )

        assert len(api.get_offer_published_chronicles(offer)) == 4


@pytest.mark.usefixtures("db_session")
class GetOffersPublishedChroniclesTest:
    def test_returns_latest_published_chronicles_per_offer(self):
        product = offers_factories.ProductFactory()
        offer_with_product = offers_factories.OfferFactory(product=product)
        other_offer_with_product = offers_factories.OfferFactory(product=product)
        offer_without_product = offers_factories.OfferFactory()
        offer_without_chronicle = offers_factories.OfferFactory()
        product_chronicles = chronicles_factories.ChronicleFactory.create_batch(
            3, products=[product], isActive=True, isSocialMediaDiffusible=True
        )
        offer_chronicles = chronicles_factories.ChronicleFactory.create_batch(
            3, offers=[offer_without_product], isActive=True, isSocialMediaDiffusible=True
        )
        # Chronicles linked to the offer are ignored when the offer has a product
        chronicles_factories.ChronicleFactory(offers=[offer_with_product], isActive=True, isSocialMediaDiffusible=True)
        offers = [offer_with_product, other_offer_with_product, offer_without_product, offer_without_chronicle]

        result = api.get_offers_published_chronicles(offers, limit=2)

        expected_product_chronicle_ids = [product_chronicles[2].id, product_chronicles[1].id]
        assert {offer_id: [chronicle.id for chronicle in chronicles] for offer_id, chronicles in result.items()} == {
            offer_with_product.id: expected_product_chronicle_ids,
            other_offer_with_product.id: expected_product_chronicle_ids,
            offer_without_product.id: [offer_chronicles[2].id, offer_chronicles[1].id],
            offer_without_chronicle.id: [],
        }

    def test_ignores_unpublished_chronicles(self):
        product = offers_factories.ProductFactory()
        offer_with_product = offers_factories.OfferFactory(product=product)
        offer_without_product = offers_factories.OfferFactory()
        published_chronicle = chronicles_factories.ChronicleFactory(
            products=[product], offers=[offer_without_product], isActive=True, isSocialMediaDiffusible=True
        )
        chronicles_factories.ChronicleFactory(
            products=[product], offers=[offer_without_product], isActive=False, isSocialMediaDiffusible=True
        )
        chronicles_factories.ChronicleFactory(
            products=[product], offers=[offer_without_product], isActive=True, isSocialMediaDiffusible=False
        )

        result = api.get_offers_published_chronicles([offer_with_product, offer_without_product], limit=5)

        assert result == {
            offer_with_product.id: [published_chronicle],
            offer_without_product.id: [published_chronicle],
        }

    def test_runs_one_query_per_link_type(self):
        product = offers_factories.ProductFactory()
        offers = offers_factories.OfferFactory.create_batch(
            3, product=product
        ) + offers_factories.OfferFactory.create_batch(3)
        for offer in offers:
            chronicles_factories.ChronicleFactory(offers=[offer], isActive=True, isSocialMediaDiffusible=True)
        chronicles_factories.ChronicleFactory(products=[product], isActive=True, isSocialMediaDiffusible=True)
        offers = (
            db.session.query(offers_models.Offer)
            .filter(offers_models.Offer.id.in_([offer.id for offer in offers]))
            .all()
        )

        # 1. chronicles linked to products
        # 2. chronicles linked to offers
        with assert_num_queries(2, expire_session=False):
            api.get_offers_published_chronicles(offers, limit=5)

    def test_no_query_without_offers(self):
        with assert_num_queries(0):
            assert api.get_offers_published_chronicles([], limit=5) == {}
