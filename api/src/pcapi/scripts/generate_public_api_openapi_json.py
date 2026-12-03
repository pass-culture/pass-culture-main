from pcapi.scripts import utils
from pcapi.utils.blueprint import Blueprint


blueprint = Blueprint(__name__, __name__)


PUBLIC_API_OPENAPI_JSON_PATH = "./documentation/static/openapi.json"


@blueprint.cli.command("generate_public_api_openapi_json")
def generate_public_api_openapi_json() -> None:
    """
    Regenerate the expected_openapi.json used in the blueprint_openapi_test
    """
    new_json = utils.fetch_openapi_json(url_prefix="")

    utils.dump_json(json_dict=new_json, path=PUBLIC_API_OPENAPI_JSON_PATH)
