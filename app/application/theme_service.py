try:
    from typing import Protocol
except ImportError:  # Python 3.7
    from typing_extensions import Protocol

from app.domain.models import AppFeatures
from app.domain.response import ThemeResponse


class _FeatureFlags(Protocol):
    def get_app_features(self) -> AppFeatures:
        """Snapshot completo de flags."""


class ThemeService:
    """Caso de uso del endpoint de theme."""

    def __init__(self, feature_flags: _FeatureFlags) -> None:
        self._feature_flags = feature_flags

    def get_theme(self) -> ThemeResponse:
        features = self._feature_flags.get_app_features()
        return ThemeResponse.model_validate(features.theme.model_dump(by_alias=True))
