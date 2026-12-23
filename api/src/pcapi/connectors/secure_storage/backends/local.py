from pcapi.connectors.secure_storage.backends.base import BaseBackend


# TODO (jcicurel-pass, 2026-12-23): implement local backend
# one option is to use the file system like in object_storage.backends.local
# another is to use a local service to mock calls to the storage
class LocalBackend(BaseBackend):
    def upload_file(self, bucket_name: str, file_path: str, key: str) -> bool:
        return True
