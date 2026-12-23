import typing

from pcapi import settings
from pcapi.utils.module_loading import import_string


if typing.TYPE_CHECKING:
    from pcapi.connectors.secure_storage.backends.local import LocalBackend
    from pcapi.connectors.secure_storage.backends.outscale import OutscaleBackend


BACKEND_PATH_BY_KEY = {
    "OutscaleBackend": "pcapi.connectors.secure_storage.backends.outscale.OutscaleBackend",
    "LocalBackend": "pcapi.connectors.secure_storage.backends.local.LocalBackend",
}


def _get_backend() -> "OutscaleBackend | LocalBackend":
    path = BACKEND_PATH_BY_KEY[settings.OUTSCALE_BACKEND]
    class_ = import_string(path)

    return class_()


def upload_file(bucket_name: str, file_path: str, key: str) -> bool:
    return _get_backend().upload_file(bucket_name, file_path, key)
