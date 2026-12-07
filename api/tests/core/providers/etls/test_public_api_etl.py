from pcapi.core.offers import constants as offers_constants
from pcapi.core.providers.etls import constants
from pcapi.core.providers.etls import public_api_etl


def test_dispatch_feature_to_the_inner_enums():
    results = public_api_etl._dispatch_features_to_inner_enums(
        [
            constants.ShowFeatures.VO,
            constants.ShowFeatures.DOLBY_VISION_3D,
            constants.ShowFeatures.RENFO_SONORE,
            constants.ShowFeatures.ONYX,
            constants.ShowFeatures.FESTIVAL,
            constants.ShowFeatures.VO,
        ]
    )
    assert set(results) == {
        offers_constants.LanguageFeatures.VO,
        offers_constants.VideoFeatures.DOLBY_VISION_3D,
        offers_constants.AccessibilityFeatures.RENFO_SONORE,
        offers_constants.VideoFeatures.ONYX,
        offers_constants.SpecialEventFeatures.FESTIVAL,
    }
