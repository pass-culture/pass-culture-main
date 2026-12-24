from io import BytesIO
from pathlib import Path

import pytest
from werkzeug.datastructures import FileStorage

from pcapi.core.offerers import factories as offerers_factories
from pcapi.core.offerers import models as offerers_models
from pcapi.core.users import factories as users_factories
from pcapi.models import db
from pcapi.models.api_errors import OBJECT_NOT_FOUND_ERROR_MESSAGE
from pcapi.utils.pdf import generate_pdf_from_html

import tests
from tests.conftest import TestClient


pytestmark = pytest.mark.usefixtures("db_session")

URL = "/structure/upload-files"
IMAGES_DIR = Path(tests.__path__[0]) / "files"


def _get_image(image_option: str):
    image_path = IMAGES_DIR / image_option
    image = image_path.read_bytes()

    return image


def _get_pdf():
    pdf_content = "<h1>Hello there</h1>"
    pdf = generate_pdf_from_html(pdf_content)

    return pdf


@pytest.mark.features(WIP_ENABLE_SIGNUP_DOCS_UPLOAD=True)
def test_upload_files(client: TestClient):
    pro = users_factories.ProFactory()
    venue = offerers_factories.VenueFactory()

    pdf = _get_pdf()
    image = _get_image("mouette_full_size.jpg")
    form = {
        "venueId": venue.id,
        "files": [
            (BytesIO(pdf), "my_file_1.pdf"),
            (BytesIO(pdf), "my_file_2.pdf"),
            (BytesIO(image), "my_file_3.png"),
        ],
        "documentTypes": [
            "DESCRIPTION",
            "RESUME_OR_PORTFOLIO",
            "SHOP_PICTURES",
        ],
    }

    client = client.with_session_auth(pro.email)
    response = client.post(URL, form=form)

    assert response.status_code == 201

    docs = db.session.query(offerers_models.VenueEligibilityDocument).all()
    assert len(docs) == 3
    assert all(
        doc.status == offerers_models.EligibilityDocumentStatus.PROVIDED and doc.venueId == venue.id for doc in docs
    )
    doc_by_type = {doc.type: doc for doc in docs}

    [file] = doc_by_type[offerers_models.EligibilityDocument.DESCRIPTION].files
    assert file.metaData["name"] == "my_file_1.pdf"
    assert file.metaData["mimetype"] == "application/pdf"
    assert file.metaData["size"] > 0

    [file] = doc_by_type[offerers_models.EligibilityDocument.RESUME_OR_PORTFOLIO].files
    assert file.metaData["name"] == "my_file_2.pdf"
    assert file.metaData["mimetype"] == "application/pdf"
    assert file.metaData["size"] > 0

    [file] = doc_by_type[offerers_models.EligibilityDocument.SHOP_PICTURES].files
    assert file.metaData["name"] == "my_file_3.png"
    assert file.metaData["mimetype"] == "image/png"
    assert file.metaData["size"] == len(image)


@pytest.mark.features(WIP_ENABLE_SIGNUP_DOCS_UPLOAD=True)
def test_upload_files_name_sanitize(client: TestClient):
    pro = users_factories.ProFactory()
    venue = offerers_factories.VenueFactory()

    pdf = _get_pdf()
    form = {
        "venueId": venue.id,
        "files": [(BytesIO(pdf), "@&é'(§è!çà)-#°_^$ù`,;:=¨*%£?.+1234567890abcdefGHIJ zñ~ .pdf")],
        "documentTypes": ["DIPLOMAS"],
    }

    client = client.with_session_auth(pro.email)
    response = client.post(URL, form=form)

    assert response.status_code == 201
    [file] = db.session.query(offerers_models.VenueEligibilityDocument).one().files
    assert file.metaData["name"] == "eeca-_u_.1234567890abcdefGHIJ_zn_.pdf"


@pytest.mark.features(WIP_ENABLE_SIGNUP_DOCS_UPLOAD=True)
def test_upload_files_global_error(client: TestClient):
    pro = users_factories.ProFactory()
    venue = offerers_factories.VenueFactory()

    pdf = _get_pdf()
    form = {
        "venueId": venue.id,
        "files": [
            (BytesIO(pdf), "my_file_1.pdf"),
            (BytesIO(pdf), "my_file_2.pdf"),
        ],
        "documentTypes": [
            "DESCRIPTION",
            "RESUME_OR_PORTFOLIO",
            "SHOP_PICTURES",
        ],
    }

    client = client.with_session_auth(pro.email)
    response = client.post(URL, form=form)

    assert response.status_code == 400
    assert response.json == {"files": ["`files` et `documentTypes` doivent avoir la même longueur"]}


@pytest.mark.features(WIP_ENABLE_SIGNUP_DOCS_UPLOAD=True)
def test_upload_files_empty_error(client: TestClient):
    pro = users_factories.ProFactory()
    venue = offerers_factories.VenueFactory()

    form = {"venueId": venue.id, "files": [], "documentTypes": []}

    client = client.with_session_auth(pro.email)
    response = client.post(URL, form=form)

    assert response.status_code == 400
    assert response.json == {"files": ["Ce champ est obligatoire"], "documentTypes": ["Ce champ est obligatoire"]}


@pytest.mark.features(WIP_ENABLE_SIGNUP_DOCS_UPLOAD=True)
def test_upload_files_doc_type_error(client: TestClient):
    pro = users_factories.ProFactory()
    venue = offerers_factories.VenueFactory()

    form = {"venueId": venue.id, "files": [BytesIO(), "my_file.png"], "documentTypes": ["WEBSITE"]}

    client = client.with_session_auth(pro.email)
    response = client.post(URL, form=form)

    assert response.status_code == 400
    assert response.json == {"documentTypes": ["Ce type de document n'est pas autorisé"]}


@pytest.mark.features(WIP_ENABLE_SIGNUP_DOCS_UPLOAD=True)
def test_upload_files_number_of_files_error(client: TestClient):
    pro = users_factories.ProFactory()
    venue = offerers_factories.VenueFactory()

    pdf = _get_pdf()
    form = {
        "venueId": venue.id,
        "files": [
            (BytesIO(pdf), "my_file_1.pdf"),
            (BytesIO(pdf), "my_file_2.pdf"),
        ],
        "documentTypes": ["PRICES", "PRICES"],
    }

    client = client.with_session_auth(pro.email)
    response = client.post(URL, form=form)

    assert response.status_code == 400
    assert response.json == {"files.PRICES": ["Le type de document PRICES accepte au maximum 1 fichier(s)"]}


# TODO: check allowed_extensions


@pytest.mark.features(WIP_ENABLE_SIGNUP_DOCS_UPLOAD=True)
def test_upload_files_file_error(client: TestClient):
    pro = users_factories.ProFactory()
    venue = offerers_factories.VenueFactory()

    image = _get_image("mouette_fake_jpg.jpg")
    form = {
        "venueId": venue.id,
        "files": [(BytesIO(image), "my_file.png"), (BytesIO(image), "my_file.pdf")],
        "documentTypes": ["DIPLOMAS", "DIPLOMAS"],
    }

    client = client.with_session_auth(pro.email)
    response = client.post(URL, form=form)

    assert response.status_code == 400
    assert response.json == {
        "files.DIPLOMAS.0": ["Le fichier fourni n'est pas une image valide"],
        "files.DIPLOMAS.1": ["Le fichier n'est pas un pdf valide"],
    }


@pytest.mark.features(WIP_ENABLE_SIGNUP_DOCS_UPLOAD=True)
@pytest.mark.parametrize(
    "filename,error",
    (
        ("", "Le nom du fichier ne peut pas être vide"),
        ("/my_file.pdf", "Le nom du fichier contient des caractères invalides"),
        # \ is removed before the route is called
        # ("my_\\file.pdf", "Le nom du fichier contient des caractères invalides"),
        ("my..file.pdf", "Le nom du fichier contient des caractères invalides"),
        (".my_file.pdf", "Le nom du fichier contient des caractères invalides"),
        ("my_file", "L'extension du fichier n'est pas autorisée"),
        ("my_file.xml", "L'extension du fichier n'est pas autorisée"),
        ("my_file.png", "L'extension du fichier ne correspond pas au mimetype"),
        (97 * "a" + ".png", "Le nom du fichier doit faire au maximum 100 caractères"),
    ),
)
def test_upload_files_name_errors(client: TestClient, filename: str, error: str):
    pro = users_factories.ProFactory()
    venue = offerers_factories.VenueFactory()

    pdf = _get_pdf()
    file = FileStorage(stream=BytesIO(pdf), filename=filename, content_type="application/pdf")
    form = {
        "venueId": venue.id,
        "files": [file],
        "documentTypes": ["DIPLOMAS"],
    }

    client = client.with_session_auth(pro.email)
    response = client.post(URL, form=form)

    assert response.status_code == 400
    assert response.json == {"files.DIPLOMAS.0": [error]}


@pytest.mark.features(WIP_ENABLE_SIGNUP_DOCS_UPLOAD=False)
def test_upload_files_without_ff(client: TestClient):
    pro = users_factories.ProFactory()
    venue = offerers_factories.VenueFactory()

    image = _get_image("mouette_full_size.jpg")
    form = {
        "venueId": venue.id,
        "files": [(BytesIO(image), "my_file.pdf")],
        "documentTypes": ["DIPLOMAS"],
    }

    client = client.with_session_auth(pro.email)
    response = client.post(URL, form=form)

    assert response.status_code == 404
    assert response.json == {"global": [OBJECT_NOT_FOUND_ERROR_MESSAGE]}


@pytest.mark.features(WIP_ENABLE_SIGNUP_DOCS_UPLOAD=True)
def test_upload_files_not_logged_in(client: TestClient):
    venue = offerers_factories.VenueFactory()

    image = _get_image("mouette_full_size.jpg")
    form = {
        "venueId": venue.id,
        "files": [(BytesIO(image), "my_file.pdf")],
        "documentTypes": ["DIPLOMAS"],
    }

    response = client.post(URL, form=form)

    assert response.status_code == 401
    assert response.json == {"global": ["Authentification nécessaire"]}
