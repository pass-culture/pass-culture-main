from dataclasses import dataclass
from enum import Enum

from . import models


ANONYMIZED_EMAIL = "anonymized_email@anonymized.passculture"
BOOK_CLUB_FORM_ID = "K20ivtdr"
CINE_CLUB_FORM_ID = "kUeY2sN4"
ALBUM_CLUB_FORM_ID = "FT7dfbBL"
CONCERT_CLUB_FORM_ID = "myrTtah4"
SCENE_CLUB_FORM_ID = "NcOeO4VQ"
MUSIC_CLUB_FORM_ID = "Yby7LqxM"
ART_CLUB_FORM_ID = "HUvT8ak1"


class BookClub(Enum):
    FORM_ID = "K20ivtdr"
    AGE_ID = "JhzoZvt9BEtw"
    CITY_ID = "3JuCg33mKsKM"
    NAME_ID = "a8i1kybF46rP"
    PRODUCT_IDENTIFIER_FIELD_ID = "CmoeTUGh6ueZ"
    CHRONICLE_ID = "Cns4xsVc2QUB"
    DIFFUSIBLE_PERSONAL_DATA_QUESTION_ID = "HDGU6kbXD5uh"
    DIFFUSIBLE_PERSONAL_DATA_ANSWER_ID = "WOTBxKezQuY9"
    SOCIAL_MEDIA_QUESTION_ID = "j9l8TcDOCNN4"
    SOCIAL_MEDIA_ANSWER_ID = "1KVoMDhUVrEd"
    OTHER_CHOICE_ID = "other"


class CineClub(Enum):
    FORM_ID = "kUeY2sN4"
    NAME_ID = "62f6nEVeTOdw"
    PRODUCT_IDENTIFIER_FIELD_ID = "nv8CkjvnYsO1"
    CHRONICLE_ID = "mhuWo0Zb9Y1d"
    DIFFUSIBLE_PERSONAL_DATA_QUESTION_ID = "pmF7QlnbpbXE"
    DIFFUSIBLE_PERSONAL_DATA_ANSWER_ID = "34TU7FpVjo5b"
    SOCIAL_MEDIA_QUESTION_ID = "CiUbpTHx9qiI"
    SOCIAL_MEDIA_ANSWER_ID = "WvzWCPCSwSgZ"
    OTHER_CHOICE_ID = "other"


class AlbumClub(Enum):
    FORM_ID = "FT7dfbBL"
    NAME_ID = "qPBOKBtFD1D5"
    CITY_ID = "8H0SNn3rMUmi"
    AGE_ID = "XyMpGPxZcBD1"
    PRODUCT_IDENTIFIER_FIELD_ID = "smwMQpSSgmwo"
    CHRONICLE_ID = "GP3ZevIqRHaa"
    DIFFUSIBLE_PERSONAL_DATA_QUESTION_ID = "JrSIh3YQudWD"
    DIFFUSIBLE_PERSONAL_DATA_ANSWER_ID = "py2SkTE8PiRe"
    SOCIAL_MEDIA_QUESTION_ID = "GBwA63s82JSl"
    SOCIAL_MEDIA_ANSWER_ID = "KTCAxRq5GtxW"


class ConcertClub(Enum):
    FORM_ID = "myrTtah4"
    NAME_ID = "66kiPjhmAlEd"
    AGE_ID = "GOzm1JeJNWIT"
    CITY_ID = "BGXNzQcR30jC"
    PRODUCT_IDENTIFIER_FIELD_ID = "KIqZcWc2cGDp"
    CHRONICLE_ID = "D2osYjC96ZLI"
    DIFFUSIBLE_PERSONAL_DATA_QUESTION_ID = "f5Wzp0ALiCOZ"
    DIFFUSIBLE_PERSONAL_DATA_ANSWER_ID = "0tE7RXiVjiBt"
    SOCIAL_MEDIA_QUESTION_ID = "zE0vDQnI5TXq"
    SOCIAL_MEDIA_ANSWER_ID = "faYFjYraG1ae"


class SceneClub(Enum):
    FORM_ID = "NcOeO4VQ"
    NAME_ID = "UD1Wxf26Ke2G"
    AGE_ID = "sPkrMJrEUyjk"
    CITY_ID = "3sIFayURpxxf"
    PRODUCT_IDENTIFIER_FIELD_ID = "FCoXd8WfU55e"
    CHRONICLE_ID = "OCyqAwseXWlU"
    DIFFUSIBLE_PERSONAL_DATA_QUESTION_ID = "1BSsq9RNvhuj"
    DIFFUSIBLE_PERSONAL_DATA_ANSWER_ID = "W3O02Ms8YzqE"
    SOCIAL_MEDIA_QUESTION_ID = "DPyzzMv09Nhk"
    SOCIAL_MEDIA_ANSWER_ID = "fFU7sSL969KT"
    OTHER_CHOICE_ID = "other"


class MusicClub(Enum):
    FORM_ID = "Yby7LqxM"
    NAME_ID = "GRspaLZA0nhW"
    AGE_ID = "ulgffmQiGTdQ"
    CITY_ID = "lSxQC9EH2OFd"
    PRODUCT_IDENTIFIER_FIELD_ID = "uDiC1Y3zuDhx"
    CHRONICLE_ID = "JYe3TJbNK61H"
    DIFFUSIBLE_PERSONAL_DATA_QUESTION_ID = "r91B9LY0tth5"
    DIFFUSIBLE_PERSONAL_DATA_ANSWER_ID = "3jjGsz8qkBS0"
    SOCIAL_MEDIA_QUESTION_ID = "VqZgZbldLKVF"
    SOCIAL_MEDIA_ANSWER_ID = "rBnyy0DTmNP8"
    OTHER_CHOICE_ID = "other"


class ArtClub(Enum):
    FORM_ID = "HUvT8ak1"
    AGE_ID = "ynbdxkOADFHd"
    NAME_ID = "V6l42pr92CKC"
    PRODUCT_IDENTIFIER_FIELD_ID = "S4sDXdr5Yr11"
    PROVIDED_TITLE_FIELD_ID = "n6k4H7IqQmt5"
    CHRONICLE_ID = "1v5PhxSU8ojP"
    DIFFUSIBLE_PERSONAL_DATA_QUESTION_ID = "FdK0AuzOgO5N"
    DIFFUSIBLE_PERSONAL_DATA_ANSWER_ID = "wWACmwNIYoBt"
    SOCIAL_MEDIA_QUESTION_ID = "IhQ9rqBZHWLe"
    SOCIAL_MEDIA_ANSWER_ID = "08stpXdebN6k"
    OTHER_CHOICE_ID = "other"


ClubEnums = (
    type[BookClub]
    | type[CineClub]
    | type[AlbumClub]
    | type[ConcertClub]
    | type[SceneClub]
    | type[MusicClub]
    | type[ArtClub]
)


@dataclass(frozen=True)
class ClubData:
    club_enum: ClubEnums
    club_type: models.ChronicleClubType
    product_identifier_type: models.ChronicleProductIdentifierType
    requires_email: bool = True
    uses_choice_label_as_provided_title: bool = False


BOOK_CLASS = ClubData(BookClub, models.ChronicleClubType.BOOK_CLUB, models.ChronicleProductIdentifierType.EAN)
CINE_CLASS = ClubData(CineClub, models.ChronicleClubType.CINE_CLUB, models.ChronicleProductIdentifierType.ALLOCINE_ID)
ALBUM_CLASS = ClubData(AlbumClub, models.ChronicleClubType.ALBUM_CLUB, models.ChronicleProductIdentifierType.EAN)
CONCERT_CLASS = ClubData(
    ConcertClub, models.ChronicleClubType.CONCERT_CLUB, models.ChronicleProductIdentifierType.OFFER_ID
)
SCENE_CLASS = ClubData(SceneClub, models.ChronicleClubType.SCENE_CLUB, models.ChronicleProductIdentifierType.OFFER_ID)
MUSIC_CLASS = ClubData(MusicClub, models.ChronicleClubType.MUSIC_CLUB, models.ChronicleProductIdentifierType.OFFER_ID)
ART_CLASS = ClubData(
    ArtClub,
    models.ChronicleClubType.ART_CLUB,
    models.ChronicleProductIdentifierType.OFFER_ID,
    requires_email=False,
    uses_choice_label_as_provided_title=True,
)


CLUB_FORM_IDS_TO_CLASS = {
    BOOK_CLUB_FORM_ID: BOOK_CLASS,
    CINE_CLUB_FORM_ID: CINE_CLASS,
    ALBUM_CLUB_FORM_ID: ALBUM_CLASS,
    CONCERT_CLUB_FORM_ID: CONCERT_CLASS,
    SCENE_CLUB_FORM_ID: SCENE_CLASS,
    MUSIC_CLUB_FORM_ID: MUSIC_CLASS,
    ART_CLUB_FORM_ID: ART_CLASS,
}
