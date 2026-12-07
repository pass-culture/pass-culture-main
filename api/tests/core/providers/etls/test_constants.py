from pcapi.core.offers import constants as offers_constants
from pcapi.core.providers.etls import constants


class ShowFeaturesTest:
    def test_accessibility_features_matches_associated_enums(self):
        assert {item.name for item in constants.ShowFeatures} == {
            item.name
            for _enum in [
                offers_constants.VisualAccessbilityFeatures,
                offers_constants.AudioAccessbilityFeatures,
                offers_constants.MentalAccessbilityFeatures,
                offers_constants.MotorAccessbilityFeatures,
                offers_constants.LanguageFeatures,
                offers_constants.VideoFeatures,
                offers_constants.SpecialEventFeatures,
            ]
            for item in _enum
        }
