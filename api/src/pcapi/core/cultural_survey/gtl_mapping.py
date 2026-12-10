import logging

from pcapi.core.cultural_survey.models import CulturalSurveyQuestionEnum


logger = logging.getLogger(__name__)


# Mapping between cultural survey (QPI) answers and GTL labels.
# This mapping is owned by the Data Science team: any change must be validated with them.
QPI_GTL_LABELS: dict[str, list[str]] = {
    "MANGAS": ["Manga / Manhwa / Man Hua", "BD généralités", "Bandes dessinées", "Comics", "Art / Illustration"],
    "ROMANCE": [
        "Romance autre",
        "Romance contemporaine",
        "Romance suspense",
        "Romance historique",
        "Romance paranormale",
        "Comédie romantique",
        "Romance Erotique",
        "Dark Romance",
    ],
    "FANTASY": ["Fantasy", "Fantastique / Terreur", "Science-fiction"],
    "THRILLER": ["Thriller", "Policier"],
    "ROMANS": ["Romans & Nouvelles", "Œuvres classiques", "Théâtre", "Poésie", "Contes / Légendes"],
    "SOCIETE": [
        "Littérature argumentative",
        "Actualités & Reportages",
        "Sciences sociales / Société",
        "Sciences politiques & Politique",
    ],
    "PHILOSOPHIE": ["Philosophie", "Psychologie / Psychanalyse"],
    "CULTURE": [
        "Art / Illustration",
        "Art éphémère",
        "Arts de l'image",
        "Arts de la table / Gastronomie",
        "Arts du spectacle",
        "Arts et civilisations",
        "Sports",
    ],
    "HISTOIRE": ["Histoire", "Archéologie", "Géographie", "Géographie du monde"],
    "LIVRES_AUCUN": [],
    "RAP": [
        "Compilations Rap",
        "Rap / Hip Hop",
        "Rap / Hip Hop américain",
        "Rap / Hip Hop francophone",
        "Rap / Hip Hop international",
        "Rap instrumental / DJing",
        "RNB francophone",
        "RNB international",
    ],
    "POP": [
        "Pop",
        "Pop 60s",
        "Pop francophone",
        "Pop internationale",
        "Pop rétro francophone",
        "Pop rétro internationale",
        "Variété européenne",
        "Variété francophone",
        "Variété internationale",
        "Variété rétro francophone",
        "Variété rétro internationale",
        "Variétés",
    ],
    "ELECTRO": ["Electro", "Electro francophone / French Touch", "Techno"],
    "METAL": [
        "Hard Rock / Heavy Metal",
        "Metal / Fusion",
        "Metal / Fusion francophone",
        "Punk / Hardcore",
        "Punk / Hardcore francophone",
    ],
    "FILMS": ["Comédies musicales / Spectacles", "Musique de Films"],
    "JAZZ": [
        "Jazz",
        "Jazz / Blues",
        "Jazz Rock / Fusion / Funk",
        "Jazz contemporain / Cool",
        "Jazz manouche",
        "Jazz vocal",
        "Compilations Jazz / Blues",
    ],
    "CLASSIQUE": [
        "Musique Classique",
        "Musique ancienne",
        "Musique baroque",
        "Messes / Requiems / Passions",
        "Opéra / Opérette / Chant lyrique",
    ],
    "MUSIQUES_AUCUN": [],
}


def get_gtl_labels_by_answer(answers: list[dict]) -> dict[str, list[str]]:
    """Returns the GTL labels of each LIVRES / MUSIQUES answer, e.g. {"MANGAS": ["Manga / Manhwa / Man Hua", ...]}."""
    labels_by_answer: dict[str, list[str]] = {}
    for answer in answers:
        if answer["question_id"] not in (
            CulturalSurveyQuestionEnum.LIVRES.value,
            CulturalSurveyQuestionEnum.MUSIQUES.value,
        ):
            continue
        for answer_id in answer["answer_ids"]:
            if answer_id not in QPI_GTL_LABELS:
                logger.warning("No GTL mapping for cultural survey answer", extra={"answer_id": answer_id})
                continue
            if QPI_GTL_LABELS[answer_id]:
                labels_by_answer[answer_id] = QPI_GTL_LABELS[answer_id]
    return labels_by_answer
