from io import BytesIO
from pathlib import Path

import pytest

from pcapi.core.offerers import factories as offerers_factories
from pcapi.core.offerers import models as offerers_models
from pcapi.core.users import factories as users_factories
from pcapi.models import db
from pcapi.utils.pdf import generate_pdf_from_html

import tests
from tests.conftest import TestClient


pytestmark = pytest.mark.usefixtures("db_session")

URL = "/structure/upload-files"
IMAGES_DIR = Path(tests.__path__[0]) / "files"


@pytest.mark.features(WIP_ENABLE_SIGNUP_DOCS_UPLOAD=True)
def test_upload_files(client: TestClient):
    pro = users_factories.ProFactory()
    venue = offerers_factories.VenueFactory()

    pdf_content = "<h1>Hello there</h1>"
    pdf = generate_pdf_from_html(pdf_content)

    image_path = IMAGES_DIR / "mouette_full_size.jpg"
    image = image_path.read_bytes()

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
    assert file.metaData["size"] == pytest.approx(3767, abs=1)

    [file] = doc_by_type[offerers_models.EligibilityDocument.RESUME_OR_PORTFOLIO].files
    assert file.metaData["name"] == "my_file_2.pdf"
    assert file.metaData["mimetype"] == "application/pdf"
    assert file.metaData["size"] == pytest.approx(3767, abs=1)

    [file] = doc_by_type[offerers_models.EligibilityDocument.SHOP_PICTURES].files
    assert file.metaData["name"] == "my_file_3.png"
    assert file.metaData["mimetype"] == "image/png"
    assert file.metaData["size"] == len(image)


@pytest.mark.features(WIP_ENABLE_SIGNUP_DOCS_UPLOAD=True)
def test_upload_files_global_error(client: TestClient):
    pro = users_factories.ProFactory()
    venue = offerers_factories.VenueFactory()

    pdf_content = "<h1>Hello there</h1>"
    pdf = generate_pdf_from_html(pdf_content)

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

    pdf_content = "<h1>Hello there</h1>"
    pdf = generate_pdf_from_html(pdf_content)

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


@pytest.mark.features(WIP_ENABLE_SIGNUP_DOCS_UPLOAD=True)
def test_upload_files_file_error(client: TestClient):
    pro = users_factories.ProFactory()
    venue = offerers_factories.VenueFactory()

    image_path = IMAGES_DIR / "mouette_fake_jpg.jpg"
    image = image_path.read_bytes()

    form = {
        "venueId": venue.id,
        "files": [(BytesIO(image), "my_file.png")],
        "documentTypes": ["DIPLOMAS"],
    }

    client = client.with_session_auth(pro.email)
    response = client.post(URL, form=form)

    assert response.status_code == 400
    assert response.json == {"files.DIPLOMAS.0": ["Le fichier fourni n'est pas une image valide"]}


@pytest.mark.features(WIP_ENABLE_SIGNUP_DOCS_UPLOAD=True)
def test_upload_files_errors(client: TestClient):
    pro = users_factories.ProFactory()
    venue = offerers_factories.VenueFactory()

    image_path = IMAGES_DIR / "mouette_full_size.jpg"
    image = image_path.read_bytes()

    form = {
        "venueId": venue.id,
        "files": [
            (BytesIO(image), "my_file.pdf"),
            (BytesIO(), "my_file.xml"),
        ],
        "documentTypes": ["DIPLOMAS", "DESCRIPTION"],
    }

    client = client.with_session_auth(pro.email)
    response = client.post(URL, form=form)

    assert response.status_code == 400
    assert response.json == {
        "files.DESCRIPTION.0": ["L'extension du fichier n'est pas autorisée"],
        "files.DIPLOMAS.0": ["Le fichier n'est pas un pdf valide"],
    }
