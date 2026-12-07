import pytest

from pcapi.core.offers import api as offers_api
from pcapi.core.offers import constants as offers_constants
from pcapi.core.offers import exceptions as offers_exceptions
from pcapi.core.providers.etls import cinema_etl_template
from pcapi.core.providers.etls import constants


def _build_screening_values(features: list[constants.ShowFeatures]) -> dict:
    return offers_api._build_screening_values(cinema_etl_template.dispatch_features_to_inner_enums(features))


def test_dispatch_feature_to_the_inner_enums():
    results = cinema_etl_template.dispatch_features_to_inner_enums(
        [
            constants.ShowFeatures.VO,
            constants.ShowFeatures.DOLBY_VISION_3D,
            constants.ShowFeatures.RENFO_SONORE,
            constants.ShowFeatures.ONYX,
            constants.ShowFeatures.FESTIVAL,
            # 2 VO in ensure there no error and both are "merged"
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


def test_dispatch_feature_to_the_inner_enums_with_ICE_3D_hack():
    results = cinema_etl_template.dispatch_features_to_inner_enums(
        [
            constants.ShowFeatures.VO,
            constants.ShowFeatures.THREE_D,
            constants.ShowFeatures.ICE,
            constants.ShowFeatures.RENFO_SONORE,
            constants.ShowFeatures.ONYX,
            constants.ShowFeatures.FESTIVAL,
        ]
    )
    assert set(results) == {
        offers_constants.LanguageFeatures.VO,
        offers_constants.VideoFeatures.ICE_3D,
        offers_constants.AccessibilityFeatures.RENFO_SONORE,
        offers_constants.VideoFeatures.ONYX,
        offers_constants.SpecialEventFeatures.FESTIVAL,
    }


class BuildScreeningValuesTest:
    @pytest.mark.parametrize(
        "features,expected",
        [
            ([constants.ShowFeatures.VF], {"language": offers_constants.LanguageFeatures.VF}),
            (
                [constants.ShowFeatures.VO, constants.ShowFeatures.IMAX],
                {"language": offers_constants.LanguageFeatures.VO, "videoFormat": offers_constants.VideoFeatures.IMAX},
            ),
            (
                [constants.ShowFeatures.VOST, constants.ShowFeatures.AVANT_PREMIERE],
                {
                    "language": offers_constants.LanguageFeatures.VOST,
                    "specialEventType": offers_constants.SpecialEventFeatures.AVANT_PREMIERE,
                },
            ),
            (
                [
                    constants.ShowFeatures.VF,
                    constants.ShowFeatures.AUDIO_DESCRIPTION,
                    constants.ShowFeatures.PMR,
                    constants.ShowFeatures.SUBTITLE_CCAP,
                ],
                {
                    "language": offers_constants.LanguageFeatures.VF,
                    "accessibility": {
                        offers_constants.AccessibilityFeatures.AUDIO_DESCRIPTION,
                        offers_constants.AccessibilityFeatures.PMR,
                        offers_constants.AccessibilityFeatures.SUBTITLE_CCAP,
                    },
                },
            ),
            (
                [constants.ShowFeatures.VF, constants.ShowFeatures.ICE, constants.ShowFeatures.THREE_D],
                {
                    "language": offers_constants.LanguageFeatures.VF,
                    "videoFormat": offers_constants.VideoFeatures.ICE_3D,
                },
            ),
        ],
    )
    def test_valid_features(self, features, expected):
        values = _build_screening_values(features)

        assert values["language"] == expected.get("language")
        assert values["videoFormat"] == expected.get("videoFormat")
        assert values["specialEventType"] == expected.get("specialEventType")
        assert set(values["accessibility"]) == expected.get("accessibility", set())

    @pytest.mark.parametrize(
        "features",
        [
            pytest.param([], id="no feature"),
            pytest.param([constants.ShowFeatures.THREE_D], id="no language"),
            pytest.param([constants.ShowFeatures.VF, constants.ShowFeatures.VO], id="two languages"),
            pytest.param(
                [constants.ShowFeatures.VF, constants.ShowFeatures.THREE_D, constants.ShowFeatures.IMAX],
                id="two video features",
            ),
            pytest.param(
                [constants.ShowFeatures.VF, constants.ShowFeatures.AVANT_PREMIERE, constants.ShowFeatures.CINE_DEBAT],
                id="two special events",
            ),
        ],
    )
    def test_invalid_features(self, features):
        with pytest.raises(offers_exceptions.InvalidScreeningFeatures):
            _build_screening_values(features)
