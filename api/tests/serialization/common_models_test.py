import pytest
from pydantic import TypeAdapter
from pydantic import ValidationError

from pcapi.serialization.common_models import City
from pcapi.serialization.common_models import PostalCode


class CityTest:
    @pytest.mark.parametrize(
        "test_input",
        [
            "a",
            "Château-Chinon (Ville)",
            "Trucy-l'Orgueilleux",
        ],
    )
    def test_valid_city(self, test_input):
        assert TypeAdapter(City).validate_python(test_input) == test_input

    @pytest.mark.parametrize("test_input", ["მარიამ", "", "  "])
    def test_invalid_characters(self, test_input):
        with pytest.raises(ValidationError):
            TypeAdapter(City).validate_python(test_input)


class PostalCodeTest:
    def test_valid_postal_code(self):
        assert TypeAdapter(PostalCode).validate_python("75000 ") == "75000"

    @pytest.mark.parametrize(
        "test_input",
        [
            "750001",
            "7A000",
            "7500",
            "",
            "  ",
            "75 000",
            "(75000)",
            "7500.",
            "750.0",
        ],
    )
    def test_invalid_postal_code(self, test_input):
        with pytest.raises(ValidationError):
            TypeAdapter(PostalCode).validate_python(test_input)
