from pcapi.scripts import utils
from pcapi.utils.blueprint import Blueprint


blueprint = Blueprint(__name__, __name__)


ADAGE_API_OPENAPI_JSON_PATH = "./tests/files/adage_openapi.json"


@blueprint.cli.command("generate_adage_api_openapi_json")
def generate_adage_api_openapi_json() -> None:
    """
    Regenerate the adage_openapi.json used in the adage openapi_test
    """
    new_json = utils.fetch_openapi_json(url_prefix="/adage/v1")

    utils.dump_json(json_dict=new_json, path=ADAGE_API_OPENAPI_JSON_PATH)
