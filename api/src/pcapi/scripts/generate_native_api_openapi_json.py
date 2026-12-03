from pcapi.scripts import utils
from pcapi.utils.blueprint import Blueprint


blueprint = Blueprint(__name__, __name__)


NATIVE_API_OPENAPI_JSON_PATH = "./tests/files/native_openapi.json"


@blueprint.cli.command("generate_native_api_openapi_json")
def generate_native_api_openapi_json() -> None:
    """
    Regenerate the expected_openapi.json used in the native_openapi_test
    """
    new_json = utils.fetch_openapi_json(url_prefix="/native")

    utils.dump_json(json_dict=new_json, path=NATIVE_API_OPENAPI_JSON_PATH)
