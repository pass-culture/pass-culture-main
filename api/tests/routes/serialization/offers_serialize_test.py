import pytest
from pydantic import TypeAdapter

from pcapi.core.offers import exceptions as offers_exceptions
from pcapi.core.offers import validation as offers_validation
from pcapi.routes.serialization.offers_serialize import OfferExtraDataInputV2
from pcapi.routes.serialization.offers_serialize import OfferExtraDataV2
from pcapi.routes.serialization.offers_serialize import PatchOfferBodyModel


class PatchOfferBodyModelExtraDataTest:
    @pytest.mark.parametrize("key", ["gtl_id", "csr_id", "nb_pages", "musicType", "showSubType", "ean"])
    def should_validate_keys_under_their_declared_name(self, key):
        body = PatchOfferBodyModel(extraData={key: "x"})

        assert body.extraData == {key: "x"}

    def should_dump_extra_data_under_its_declared_names(self):
        body = PatchOfferBodyModel(extraData={"gtl_id": "010101010", "showType": "400"})

        updates = body.model_dump(by_alias=True, exclude_unset=True)

        assert updates["extraData"] == {"gtl_id": "010101010", "showType": "400"}

    @pytest.mark.parametrize("key", ["malicious_data", "show_type"])
    def should_reject_unknown_keys(self, key):
        with pytest.raises(ValueError) as error:
            PatchOfferBodyModel(extraData={key: "400"})

        assert error.value.errors()[0]["type"] == "extra_forbidden"

    def should_expose_ean_format_only_for_offer_input(self):
        input_schema = TypeAdapter(OfferExtraDataInputV2).json_schema()
        response_schema = TypeAdapter(OfferExtraDataV2).json_schema()

        assert input_schema["properties"]["ean"]["anyOf"][0]["pattern"] == r"^(?:[0-9]{13})?$"
        assert "pattern" not in response_schema["properties"]["ean"]["anyOf"][0]

    @pytest.mark.parametrize("ean", ["", "0123456789012"])
    def should_accept_valid_ean(self, ean):
        offers_validation._check_ean_field(ean)

    @pytest.mark.parametrize("ean", ["123", "123456789012a", "12345678901234", "١٢٣٤٥٦٧٨٩٠١٢٣"])
    def should_reject_invalid_ean(self, ean):
        with pytest.raises(offers_exceptions.OfferException):
            offers_validation._check_ean_field(ean)
