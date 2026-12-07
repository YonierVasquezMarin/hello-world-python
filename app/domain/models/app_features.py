from pydantic import BaseModel, ConfigDict, Field


class Theme(BaseModel):
    """Sección `theme` del feature. Conserva propiedades además de `baseColor`."""

    model_config = ConfigDict(extra="allow", populate_by_name=True)

    base_color: str = Field(alias="baseColor", pattern=r"^#[0-9A-Fa-f]{6}$")


class AppFeatures(BaseModel):
    """Snapshot de flags. Las secciones conocidas están tipadas; el resto se conserva."""

    model_config = ConfigDict(extra="allow", populate_by_name=True)

    theme: Theme
