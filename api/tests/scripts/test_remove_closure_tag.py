from unittest import mock

import pytest

from pcapi.core.criteria import api as criteria_api
from pcapi.core.history import constants as history_constants
from pcapi.core.offerers import factories as offerers_factories
from pcapi.scripts.del_tag_on_venues_with_updated_siret import main


pytestmark = pytest.mark.usefixtures("db_session")


def test_remove_tag():
    SIRET = "42898970103732"
    venue = offerers_factories.VenueFactory(siret=SIRET, managingOfferer__siren=SIRET[:9])
    closure_request_tag = criteria_api.get_closure_request_tag()
    criteria_api.link_criterion_to_venue(closure_request_tag, venue)

    with mock.patch("pcapi.scripts.del_tag_on_venues_with_updated_siret.main.execute_query") as execute_query:
        execute_query.return_value = [main.ClosedVenueSirenModel(siret=SIRET)]
        main.main(apply=True)

    assert venue.criteria == []
    assert len(venue.action_history) == 1
    assert venue.action_history[0].actionType == history_constants.ActionType.INFO_MODIFIED
    assert venue.action_history[0].extraData == {
        "modified_info": {"criteria": {"new_info": None, "old_info": ["Fermeture demandée au partenaire culturel"]}}
    }
