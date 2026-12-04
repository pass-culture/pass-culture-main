import json

from flask import current_app as app

from pcapi.core.users.sessions import install_routed_login
from pcapi.routes import install_all_routes


def fetch_openapi_json(url_prefix: str) -> dict:
    """Get Open API json from flask server"""

    install_all_routes(app)
    install_routed_login()
    client = app.test_client()
    response = client.get(f"{url_prefix}/openapi.json")

    assert isinstance(response.json, dict)
    return response.json


def dump_json(json_dict: dict, path: str) -> None:
    """Dump json in provided path to allow comparing in tests"""

    with open(path, "w", encoding="UTF-8") as f:
        json.dump(json_dict, f, indent=4, sort_keys=True)
