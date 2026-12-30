from abc import ABC
from abc import abstractmethod


class BaseBackend(ABC):
    @abstractmethod
    def upload_file(self, bucket_name: str, file_path: str, key: str) -> bool:
        raise NotImplementedError()
