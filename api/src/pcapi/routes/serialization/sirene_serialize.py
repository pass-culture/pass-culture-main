import os
import typing
from dataclasses import dataclass
from io import BytesIO

import pydantic
import pypdf
from pydantic.json_schema import SkipJsonSchema
from pydantic_core import ValidationError
from pypdf.errors import PyPdfError
from spectree.models import BaseFile
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from pcapi.core.offerers import models as offerers_models
from pcapi.core.offerers import schemas as offerers_schemas
from pcapi.core.offerers import structure_signup_api
from pcapi.core.offers.exceptions import ImageValidationError
from pcapi.core.offers.validation import check_image
from pcapi.routes.serialization import HttpBodyModel
from pcapi.routes.serialization.utils import get_pydantic_error_details
from pcapi.routes.serialization.utils import raise_error_from_location
from pcapi.serialization.exceptions import PydanticError
from pcapi.serialization.utils import ArgsAsListBeforeValidator
from pcapi.serialization.utils import SiretField


def _validate_no_duplicate(value: list) -> list:
    if len(value) != len(set(value)):
        raise PydanticError("Une valeur est en doublon")

    return value


TargetsField = typing.Annotated[
    list[offerers_models.TargetAudience],
    pydantic.AfterValidator(_validate_no_duplicate),
    pydantic.Field(min_length=1, max_length=2),
]


class SignupSimulationMessageModel(HttpBodyModel):
    level: structure_signup_api.SignupSimulationMessageLevel
    type: structure_signup_api.SignupSimulationMessageType


class SignupSimulationResponseModel(HttpBodyModel):
    eligibility_documents: list[offerers_models.EligibilityDocument]
    messages: list[SignupSimulationMessageModel]


class SignupSimulationPayload(HttpBodyModel):
    siret: SiretField
    is_open_to_public: bool
    targets: TargetsField
    activity: offerers_models.ActivityOpenToPublic | offerers_models.ActivityNotOpenToPublic


class SignupSimulationSummaryPayload(HttpBodyModel):
    email: pydantic.EmailStr
    siret: SiretField
    is_open_to_public: bool
    targets: TargetsField
    activity: offerers_models.ActivityOpenToPublic | offerers_models.ActivityNotOpenToPublic


class LocationModelV2(HttpBodyModel, offerers_schemas.CoreLocationModelV2):
    pass


class StructureDataBodyModel(HttpBodyModel):
    siret: str
    siren: str | None
    name: str | None
    apeCode: str | None
    location: LocationModelV2 | None
    isDiffusible: bool


MAX_VENUE_ELIGIBILITY_FILE_SIZE: typing.Final = 5_000_000  # 5 MB
MAX_VENUE_ELIGIBILITY_FILE_NAME_LENGTH: typing.Final = 100

PDF_EXTENSION: typing.Final = ".pdf"
JPG_EXTENSION: typing.Final = ".jpg"
JPEG_EXTENSION: typing.Final = ".jpeg"
PNG_EXTENSION: typing.Final = ".png"
IMAGE_EXTENSIONS: typing.Final = frozenset([JPG_EXTENSION, JPEG_EXTENSION, PNG_EXTENSION])
ALL_EXTENSIONS: typing.Final = frozenset([PDF_EXTENSION, JPG_EXTENSION, JPEG_EXTENSION, PNG_EXTENSION])

# https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/MIME_types/Common_types
MIME_TYPE_BY_EXTENSION: typing.Final = {
    PDF_EXTENSION: "application/pdf",
    JPG_EXTENSION: "image/jpeg",
    JPEG_EXTENSION: "image/jpeg",
    PNG_EXTENSION: "image/png",
}

PDF_ELEMENTS_TO_REMOVE: typing.Final = (
    "/JS",
    "/JavaScript",
    "/OpenAction",
    "/EF",
    "/EmbeddedFiles",
    "/FileAttachments",
)


@dataclass(frozen=True, slots=True, kw_only=True)
class EligibilityDocumentConstraints:
    allowed_extensions: frozenset[str] = ALL_EXTENSIONS
    max_length: int


CONSTRAINTS_BY_DOCUMENT_TYPE: typing.Final = {
    offerers_models.EligibilityDocument.RESUME_OR_PORTFOLIO: EligibilityDocumentConstraints(max_length=3),
    offerers_models.EligibilityDocument.DIPLOMAS: EligibilityDocumentConstraints(max_length=5),
    offerers_models.EligibilityDocument.SOUND_DESIGN_DIPLOMAS: EligibilityDocumentConstraints(max_length=2),
    offerers_models.EligibilityDocument.PRICES: EligibilityDocumentConstraints(max_length=1),
    offerers_models.EligibilityDocument.SHOP_PICTURES: EligibilityDocumentConstraints(max_length=5),
    offerers_models.EligibilityDocument.SOUND_STUDIO_PICTURES: EligibilityDocumentConstraints(max_length=10),
    offerers_models.EligibilityDocument.CRIMINAL_RECORDS: EligibilityDocumentConstraints(
        max_length=1, allowed_extensions=frozenset([PDF_EXTENSION])
    ),
    offerers_models.EligibilityDocument.DESCRIPTION: EligibilityDocumentConstraints(max_length=1),
}


@dataclass(frozen=True, slots=True, kw_only=True)
class FileResult:
    sanitized_file_name: str
    mimetype: str
    content: bytes


@dataclass(frozen=True, slots=True, kw_only=True)
class FileError:
    index: int
    error: str


@dataclass(slots=True, kw_only=True)
class DocumentResult:
    type: offerers_models.EligibilityDocument
    error: str | None
    file_results: list[FileResult]
    file_errors: list[FileError]


class PdfError(Exception):
    pass


class FileNameError(Exception):
    pass


class UploadEligibiliyDocumentsPayload(HttpBodyModel):
    venueId: int
    files: typing.Annotated[list[BaseFile], ArgsAsListBeforeValidator] = pydantic.Field(min_length=1)
    documentTypes: typing.Annotated[list[offerers_models.EligibilityDocument], ArgsAsListBeforeValidator] = (
        pydantic.Field(min_length=1)
    )

    # this field allows us to store the processed files during validation and is not part of the schema
    document_results: SkipJsonSchema[list[DocumentResult]] = pydantic.Field(exclude=True, default=[])

    @pydantic.field_validator("documentTypes", mode="after")
    @classmethod
    def validate_types(
        cls, document_types: list[offerers_models.EligibilityDocument]
    ) -> list[offerers_models.EligibilityDocument]:
        if any(
            doc_type in {offerers_models.EligibilityDocument.WEBSITE, offerers_models.EligibilityDocument.OTHER}
            for doc_type in document_types
        ):
            raise PydanticError("Ce type de document n'est pas autorisé")

        return document_types

    @pydantic.model_validator(mode="after")
    def validate_payload(self) -> typing.Self:
        if len(self.files) != len(self.documentTypes):
            raise_error_from_location(
                invalid_value=None, loc="files", msg="`files` et `documentTypes` doivent avoir la même longueur"
            )

        files_by_document_type = self._get_files_by_document_type()
        self.document_results = [
            self._validate_document(document_type, files) for document_type, files in files_by_document_type.items()
        ]

        errors = []
        for document_result in self.document_results:
            if document_result.error is not None:
                errors.append(
                    get_pydantic_error_details(
                        invalid_value=None, loc=f"files.{document_result.type.name}", msg=document_result.error
                    )
                )

            for file_error in document_result.file_errors:
                errors.append(
                    get_pydantic_error_details(
                        invalid_value=None,
                        loc=f"files.{document_result.type.name}.{file_error.index}",
                        msg=file_error.error,
                    )
                )

        if errors:
            raise ValidationError.from_exception_data(title="FilesError", line_errors=errors)

        return self

    def _get_files_by_document_type(self) -> dict[offerers_models.EligibilityDocument, list[FileStorage]]:
        files_by_document_type: dict[offerers_models.EligibilityDocument, list[FileStorage]] = {}

        for document_type, file in zip(self.documentTypes, self.files):
            files_by_document_type.setdefault(document_type, [])
            # the pydantic model needs BaseFile to generate a valid json schema
            # but at runtime flask uses FileStorage objects
            typed_file = typing.cast(FileStorage, file)
            files_by_document_type[document_type].append(typed_file)

        return files_by_document_type

    def _validate_document(
        self, document_type: offerers_models.EligibilityDocument, files: list[FileStorage]
    ) -> DocumentResult:
        doc_result = DocumentResult(type=document_type, error=None, file_results=[], file_errors=[])
        constraints = CONSTRAINTS_BY_DOCUMENT_TYPE[document_type]

        if len(files) > constraints.max_length:
            doc_result.error = (
                f"Le type de document {document_type.name} accepte au maximum {constraints.max_length} fichier(s)"
            )
            return doc_result

        for i, file in enumerate(files):
            # check the size
            file.seek(0)
            file_content: bytes = file.read()
            file_size = len(file_content)

            if file_size > MAX_VENUE_ELIGIBILITY_FILE_SIZE:
                doc_result.file_errors.append(FileError(index=i, error="Le fichier est trop volumineux"))
                continue

            # check and sanitize file name
            try:
                sanitized_file_name, file_ext = self._check_file_name(
                    file_name=file.filename, mimetype=file.mimetype, allowed_extensions=constraints.allowed_extensions
                )
            except FileNameError as e:
                doc_result.file_errors.append(FileError(index=i, error=str(e)))
                continue

            # check file content
            is_pdf = file_ext == PDF_EXTENSION
            is_image = file_ext in IMAGE_EXTENSIONS

            file_error: FileError | None = None
            if is_pdf:
                try:
                    pdf_content = self._check_pdf(file_content)
                except PdfError as e:
                    file_error = FileError(index=i, error=str(e))
                else:
                    pdf_content.seek(0)
                    file_content = pdf_content.read()

            elif is_image:
                try:
                    # min / max values to be confirmed
                    check_image(
                        image_as_bytes=file_content,
                        min_width=10,
                        min_height=10,
                        max_width=5000,
                        max_height=5000,
                        max_size=MAX_VENUE_ELIGIBILITY_FILE_SIZE,
                    )
                except ImageValidationError as e:
                    file_error = FileError(index=i, error=str(e))

            if file_error is not None:
                doc_result.file_errors.append(file_error)
                continue

            file_result = FileResult(
                sanitized_file_name=sanitized_file_name, mimetype=file.mimetype, content=file_content
            )
            doc_result.file_results.append(file_result)

        return doc_result

    @staticmethod
    def _check_file_name(file_name: str | None, mimetype: str, allowed_extensions: frozenset[str]) -> tuple[str, str]:
        if not file_name:
            raise FileNameError("Le nom du fichier ne peut pas être vide")

        invalid_chars = ("/", "\\", "..")
        if any(char in file_name for char in invalid_chars) or file_name.startswith("."):
            raise FileNameError("Le nom du fichier contient des caractères invalides")

        sanitized_file_name = secure_filename(file_name)
        if len(sanitized_file_name) > MAX_VENUE_ELIGIBILITY_FILE_NAME_LENGTH:
            raise FileNameError(
                f"Le nom du fichier doit faire au maximum {MAX_VENUE_ELIGIBILITY_FILE_NAME_LENGTH} caractères"
            )

        file_ext = os.path.splitext(sanitized_file_name)[-1]
        if file_ext not in allowed_extensions:
            raise FileNameError("L'extension du fichier n'est pas autorisée")

        expected_mime_type = MIME_TYPE_BY_EXTENSION[file_ext]
        if expected_mime_type != mimetype:
            raise FileNameError("L'extension du fichier ne correspond pas au mimetype")

        return sanitized_file_name, file_ext

    @staticmethod
    def _check_pdf(file_content: bytes) -> BytesIO:
        try:
            reader = pypdf.PdfReader(BytesIO(file_content))
        except PyPdfError:
            raise PdfError("Le fichier n'est pas un pdf valide")

        writer = pypdf.PdfWriter()
        for page in reader.pages:
            for element in PDF_ELEMENTS_TO_REMOVE:
                if element in page:
                    del page[element]

            writer.add_page(page)

        result = BytesIO()
        writer.write(result)

        return result


class UploadEligibiliyDocumentsResponse(HttpBodyModel):
    id: int
