import logging
import threading
import typing

import boto3
from botocore.exceptions import ClientError

from pcapi import settings
from pcapi.connectors.secure_storage.backends.base import BaseBackend


if typing.TYPE_CHECKING:
    from boto3.s3.transfer import TransferConfig

logger = logging.getLogger(__name__)

_thread_local_boto_session_container = threading.local()


# boto3 client class is generated at runtime with no static typing
# we specify here the typing of the methods we use according to the doc
class S3Client(typing.Protocol):
    # https://docs.aws.amazon.com/boto3/latest/reference/services/s3/client/upload_file.html
    def upload_file(
        self,
        Filename: str,
        Bucket: str,
        Key: str,
        ExtraArgs: dict | None = None,
        Callback: typing.Callable | None = None,
        Config: "TransferConfig | None" = None,
    ) -> bool:
        pass


def _get_boto_session() -> boto3.Session:
    # Do not use `boto3.client()`, it is not thread safe. Instead, get
    # a session (and keep it for the whole duration of this thread,
    # since it's a bit costly to create).

    if not hasattr(_thread_local_boto_session_container, "session"):
        _thread_local_boto_session_container.session = boto3.Session()

    return _thread_local_boto_session_container.session


def _get_upload_client() -> S3Client:
    session = _get_boto_session()
    client = session.client(
        "s3",
        aws_access_key_id=settings.OUTSCALE_SIGNUP_DOC_UPLOAD_ACCESS_KEY,
        aws_secret_access_key=settings.OUTSCALE_SIGNUP_DOC_UPLOAD_SECRET_KEY,
        region_name=settings.OUTSCALE_REGION,
        endpoint_url=settings.OUTSCALE_ENDPOINT_URL,
    )

    return client


class OutscaleBackend(BaseBackend):
    def upload_file(self, bucket_name: str, file_path: str, key: str) -> bool:
        client = _get_upload_client()

        try:
            client.upload_file(
                Filename=file_path,
                Bucket=bucket_name,
                Key=key,
                ExtraArgs={"ACL": "bucket-owner-full-control"},
            )

        except FileNotFoundError:
            logger.warning("Could not find file to upload to Outscale bucket")
            return False

        except ClientError as e:
            logger.exception(
                "Could not upload file to Outscale bucket",
                extra={
                    "original_error_msg": str(e),
                    "error_code": e.response["Error"]["Code"],
                    "error_status_code": e.response["Error"].get("HTTPStatusCode"),
                    "error_message": e.response["Error"]["Message"],
                    "error_type": e.response["Error"].get("Type"),
                },
            )
            return False

        return True
