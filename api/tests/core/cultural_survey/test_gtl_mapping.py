import logging

from pcapi.core.cultural_survey.cultural_survey import LIVRES_ANSWERS
from pcapi.core.cultural_survey.cultural_survey import MUSIQUES_ANSWERS
from pcapi.core.cultural_survey.gtl_mapping import QPI_GTL_LABELS
from pcapi.core.cultural_survey.gtl_mapping import get_gtl_labels_by_answer


def test_all_book_and_music_answers_have_a_mapping():
    assert set(QPI_GTL_LABELS) == {answer.id.value for answer in LIVRES_ANSWERS + MUSIQUES_ANSWERS}
    assert all(QPI_GTL_LABELS[answer] for answer in QPI_GTL_LABELS if not answer.endswith("_AUCUN"))
    assert QPI_GTL_LABELS["LIVRES_AUCUN"] == QPI_GTL_LABELS["MUSIQUES_AUCUN"] == []


def test_labels_are_grouped_by_answer_and_other_questions_are_ignored():
    answers = [
        {"question_id": "SORTIES", "answer_ids": ["MANGAS", "FESTIVAL"]},
        {"question_id": "LIVRES", "answer_ids": ["MANGAS", "CULTURE", "MANGAS"]},
        {"question_id": "MUSIQUES", "answer_ids": ["MUSIQUES_AUCUN"]},
    ]

    labels_by_answer = get_gtl_labels_by_answer(answers)

    assert labels_by_answer == {"MANGAS": QPI_GTL_LABELS["MANGAS"], "CULTURE": QPI_GTL_LABELS["CULTURE"]}
    assert get_gtl_labels_by_answer([]) == {}


def test_unknown_answer_is_logged(caplog):
    with caplog.at_level(logging.WARNING):
        labels = get_gtl_labels_by_answer([{"question_id": "LIVRES", "answer_ids": ["INCONNU"]}])

    assert labels == {}
    assert caplog.records[0].extra["answer_id"] == "INCONNU"
