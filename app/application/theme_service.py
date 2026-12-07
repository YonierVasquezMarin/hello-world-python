try:
    from typing import Protocol
except ImportError:  # Python 3.7
    from typing_extensions import Protocol

from pydantic import BaseModel, ConfigDict, Field

from app.domain.models import AppFeatures


class BaseColor(BaseModel):
    """Proyección del color base que responde el endpoint."""

    model_config = ConfigDict(populate_by_name=True)

    base_color: str = Field(alias="baseColor", pattern=r"^#[0-9A-Fa-f]{6}$")


class _FeatureFlags(Protocol):
    def get_app_features(self) -> AppFeatures:
        """Snapshot completo de flags."""


class ThemeService:
    """Caso de uso del endpoint de color base."""

    def __init__(self, feature_flags: _FeatureFlags) -> None:
        self._feature_flags = feature_flags

    def get_base_color(self) -> BaseColor:
        features = self._feature_flags.get_app_features()
        return BaseColor(base_color=features.theme.base_color)
